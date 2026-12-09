import json
from pathlib import Path
import pandas as pd, numpy as np, streamlit as st, plotly.graph_objects as go, plotly.express as px
ROOT=Path(__file__).parent; AN=ROOT/'analysis'
GEO=ROOT/'data'/'geo'/'prefectures_cod_ab_2020.geojson'
CY,RD,GO,GR,VI,BL='#007F9B','#C9364F','#B87500','#138A5B','#6651A8','#356AA0'
# Charte thématique : chaque service public garde la même couleur dans toutes les vues.
THEME={'eau':CY,'electricite':GO,'etat_civil':VI,'population':BL,'alerte':RD,'progres':GR}
THEME_SCALES={'population':'Blues','electricite':'YlOrBr','agences':'PuBu','couverture':'Teal','besoin':'OrRd','modele':'Purples'}
REGCOL={'DAGL':RD,'MARITIME':GO,'PLATEAUX':GR,'CENTRALE':VI,'KARA':BL,'SAVANES':CY}
REGNAME={'DAGL':'Grand Lomé','MARITIME':'Maritime','PLATEAUX':'Plateaux','CENTRALE':'Centrale','KARA':'Kara','SAVANES':'Savanes'}
PN={'AGOE-NYIVE':'Agoé-Nyivé','ANIE':'Anié','AVE':'Avé','KPELE':'Kpélé','KERAN':'Kéran','MO':'Mô','TONE':'Tône','CINKASSE':'Cinkassé','TANDJOARE':'Tandjoaré','AKEBOU':'Akébou','OTI-SUD':'Oti-Sud','KPENDJAL-OUEST':'Kpendjal-Ouest','EST-MONO':'Est-Mono','BAS-MONO':'Bas-Mono','MOYEN-MONO':'Moyen-Mono'}
pname=lambda p:PN.get(p,p.title()); rname=lambda r:REGNAME.get(r,r.title())
def pfmt(x,d=0): return f"{x:,.{d}f}".replace(',',' ').replace('.',',')
@st.cache_data
def load():
    P=pd.read_csv(AN/'prefectures_scores.csv'); P['nom']=P.prefecture.map(pname); P['reg']=P.region.map(rname)
    A=pd.read_csv(AN/'agences_clean.csv'); A['nom_pref']=A.prefecture.map(pname); A['reg']=A.region_nom_bdd
    C=pd.read_csv(AN/'communes_2022.csv'); C['pref_nom']=C.prefecture.map(pname)
    C=C.merge(P[['prefecture','reg','region']],on='prefecture')
    return dict(P=P,A=A,C=C,K=pd.read_csv(AN/'cantons_2022.csv'),R=pd.read_csv(AN/'regions_2022.csv'),U=pd.read_csv(AN/'unites_comparables_2010_2022.csv'),E=pd.read_csv(AN/'etat_civil_clean.csv'),I=pd.read_csv(AN/'documents_identite.csv'),
      L1=pd.read_csv(AN/'lorenz_agences.csv'),L2=pd.read_csv(AN/'lorenz_electricite.csv'),
      GEO=load_prefecture_geojson(P.prefecture))


def load_prefecture_geojson(prefecture_codes):
    with GEO.open(encoding='utf-8') as source:
        boundaries=json.load(source)
    features=boundaries.get('features',[])
    codes=[feature.get('properties',{}).get('prefecture') for feature in features]
    expected=set(prefecture_codes)
    if len(features)!=39 or len(set(codes))!=39 or set(codes)!=expected:
        raise ValueError('La carte doit contenir exactement les 39 préfectures du recensement 2022.')
    return boundaries


def allocate_national_total_by_population(total, prefectures):
    if not np.isfinite(total) or total<0:
        raise ValueError('Le total national à répartir doit être un nombre fini positif ou nul.')
    population=pd.to_numeric(prefectures['pop2022'],errors='coerce')
    if population.isna().any() or (population<0).any() or population.sum()<=0:
        raise ValueError('La population de référence doit être complète et positive.')
    return pd.DataFrame({
        'prefecture':prefectures['prefecture'].to_numpy(),
        'volume_modele':total*population.to_numpy()/population.sum(),
        'part_population_pct':population.to_numpy()/population.sum()*100,
    },index=prefectures.index)


def apply_agency_filters(prefectures, agencies, communes, operators):
    result = prefectures.copy()
    operator_counts = (
        agencies.groupby(["prefecture", "operateur"])
        .size()
        .unstack(fill_value=0)
        .reindex(index=result.prefecture, columns=["TdE", "CEET"], fill_value=0)
    )
    for operator in ("TdE", "CEET"):
        result[f"ag_{operator}"] = operator_counts[operator].to_numpy()

    if agencies.empty:
        coverage = pd.DataFrame(columns=["communes_couvertes", "communes_2op"])
    else:
        matched = agencies.merge(
            communes[["prefecture", "key"]],
            left_on=["prefecture", "commune"],
            right_on=["prefecture", "key"],
            how="inner",
        )
        operators_per_commune = (
            matched.groupby(["prefecture", "key"]).operateur.nunique().rename("n_operateurs").reset_index()
        )
        coverage = operators_per_commune.groupby("prefecture").agg(
            communes_couvertes=("n_operateurs", "size"),
            communes_2op=("n_operateurs", lambda values: int((values == 2).sum()) if len(set(operators)) == 2 else 0),
        )

    result["communes_couvertes"] = (
        result.prefecture.map(coverage["communes_couvertes"]).fillna(0).astype(int)
        if "communes_couvertes" in coverage else 0
    )
    result["communes_2op"] = (
        result.prefecture.map(coverage["communes_2op"]).fillna(0).astype(int)
        if "communes_2op" in coverage else 0
    )
    result["ag_total"] = result["ag_TdE"] + result["ag_CEET"]
    result["ag_pour_100k"] = result["ag_total"] / result.pop2022 * 1e5
    result["hab_par_agence"] = result.pop2022.div(result.ag_total.where(result.ag_total.ne(0)))
    result["couverture_communes_pct"] = result.communes_couvertes.div(result.communes) * 100
    return result


def weighted_gini(population, values):
    population = np.asarray(population, dtype=float)
    values = np.asarray(values, dtype=float)
    valid = np.isfinite(population) & np.isfinite(values) & (population > 0) & (values >= 0)
    population = population[valid]
    values = values[valid]
    if population.size == 0 or population.sum() <= 0 or values.sum() <= 0:
        return float("nan")
    pop_share, value_share = weighted_lorenz(population, values)
    return float(1 - 2 * np.trapezoid(value_share, pop_share))


def weighted_lorenz(population, values):
    population = np.asarray(population, dtype=float)
    values = np.asarray(values, dtype=float)
    valid = np.isfinite(population) & np.isfinite(values) & (population > 0) & (values >= 0)
    population = population[valid]
    values = values[valid]
    if population.size == 0 or population.sum() <= 0 or values.sum() <= 0:
        return np.array([0.0, 1.0]), np.array([0.0, 1.0])
    order = np.argsort(values / population)
    pop_share = np.r_[0, np.cumsum(population[order]) / population.sum()]
    value_share = np.r_[0, np.cumsum(values[order]) / values.sum()]
    return pop_share, value_share


def need_score_components(prefectures, electricity_column):
    def scale(values):
        span = values.max() - values.min()
        return (values - values.min()) / span * 100 if span else pd.Series(100.0, index=values.index)

    agency_cap = prefectures.ag_pour_100k.quantile(.95)
    return pd.DataFrame({
        "score_elec": scale(prefectures[electricity_column]),
        "score_agences": scale(prefectures.ag_pour_100k.clip(upper=agency_cap)),
        "score_couverture": prefectures.couverture_communes_pct,
    }, index=prefectures.index)


def calculate_need_index(prefectures, electricity_column, weights=(40, 30, 30)):
    components = need_score_components(prefectures, electricity_column)
    total_weight = sum(weights) or 1
    return 100 - (
        components.to_numpy() @ (np.asarray(weights, dtype=float) / total_weight)
    )
CSS="""<style>
:root{--ink:#10243D;--muted:#5C7088;--line:#D7E2EC;--cyan:#007F9B;--gold:#B87500}
.stApp{background:linear-gradient(135deg,#F8FBFD 0%,#EEF4F7 55%,#F8F5EE 100%);color:var(--ink)}
.block-container{padding:2rem 2.5rem 3rem;max-width:1480px}
[data-testid=stSidebar]{background:#10243D;border-right:4px solid #D7A83A}
[data-testid=stSidebar] *{color:#F4F7FA}
[data-testid=stSidebar] .stCaption{color:#B9C8D8!important}
[data-testid=stSidebar] [data-testid=stImage]{margin-bottom:-.35rem}
section[data-testid=stSidebar] button[data-testid^=stBaseButton-]{background:#D7A83A!important;border:1px solid #E7C66D!important;border-radius:6px!important;color:#10243D!important;font-weight:800!important;box-shadow:0 4px 10px rgba(0,0,0,.16);transition:transform .15s ease,background .15s ease}
section[data-testid=stSidebar] button[data-testid^=stBaseButton-] p,section[data-testid=stSidebar] button[data-testid^=stBaseButton-] span{color:#10243D!important;font-weight:800!important}
section[data-testid=stSidebar] button[data-testid^=stBaseButton-]:hover{background:#F0CC6D!important;border-color:#F7DD9A!important;color:#10243D!important;transform:translateY(-1px)}
section[data-testid=stSidebar] button[data-testid^=stBaseButton-]:focus-visible{outline:3px solid #70D7DE!important;outline-offset:2px}
section[data-testid=stSidebar] button[data-testid^=stBaseButton-]:disabled{background:#6E8296!important;border-color:#8094A6!important;color:#EAF0F4!important;opacity:.8}
section[data-testid=stSidebar] button[data-testid^=stBaseButton-]:disabled p,section[data-testid=stSidebar] button[data-testid^=stBaseButton-]:disabled span{color:#EAF0F4!important}
.kick{font-family:'Trebuchet MS',sans-serif;color:#007F9B;letter-spacing:.16em;font-size:.7rem;font-weight:800;text-transform:uppercase}
[data-testid=stSidebar] .kick{color:#70D7DE}
h1{color:var(--ink)!important;font-family:Georgia,serif;font-size:2.35rem!important;letter-spacing:0!important;line-height:1.08!important;margin-bottom:.25rem!important}
h2,h3{color:var(--ink)!important;letter-spacing:0!important}
[data-testid=stSidebar] h3{color:#FFFFFF!important;font-family:Georgia,serif}
[data-testid=stSidebar] [data-testid=stRadio] label{border-radius:6px;padding:.42rem .55rem;margin:.08rem 0;color:#DDE8F2!important}
[data-testid=stSidebar] [data-testid=stRadio] label:hover{background:#1B3A56}
[data-testid=stSidebar] [data-testid=stRadio] div[role=radiogroup]>label[data-checked=true]{background:#D7A83A;color:#10243D!important}
[data-testid=stSidebar] [data-testid=stRadio] div[role=radiogroup]>label[data-checked=true] p{color:#10243D!important}
[data-testid=stSidebar] [data-testid=stRadio] label:has(input:checked){background:#D7A83A;color:#10243D!important}
[data-testid=stSidebar] [data-testid=stRadio] label:has(input:checked) p{color:#10243D!important;font-weight:800}
.kpi{background:rgba(255,255,255,.86);border:1px solid var(--line);border-top:4px solid #007F9B;border-radius:7px;padding:14px 15px;height:100%;box-shadow:0 5px 18px rgba(16,36,61,.06)}
.kpi .v{font-size:clamp(1rem,1.65vw,1.9rem);font-weight:800;line-height:1.1;white-space:nowrap;color:var(--ink)!important}.kpi .l{font-size:.76rem;color:var(--muted);line-height:1.35;word-break:normal;overflow-wrap:normal;margin-top:7px}
.sig{border-left:4px solid #007F9B;background:rgba(255,255,255,.78);padding:12px 16px;border-radius:0 7px 7px 0;margin:.75rem 0;color:var(--ink);box-shadow:0 3px 12px rgba(16,36,61,.04)}
.warn{border-left:4px solid #D7A83A;background:#FFF8E8;padding:10px 15px;border-radius:0 7px 7px 0;font-size:.88rem;margin:.6rem 0;color:#5E460D}
.tour{background:#E5F5F5;border:1px solid #83C7CC;border-radius:7px;padding:11px 16px;margin-bottom:.9rem;color:var(--ink)}
[data-testid=stMetric]{background:#FFFFFF;border:1px solid var(--line);border-radius:7px;padding:10px}
[data-testid=stTabs] button{font-weight:700;color:var(--muted)}
[data-testid=stTabs] button[aria-selected=true]{color:#007F9B}
[data-testid=stDataFrame]{border:1px solid var(--line);border-radius:7px}
.context-strip{display:flex;gap:.55rem;flex-wrap:wrap;margin:.35rem 0 1.15rem;padding:.65rem .8rem;border-top:1px solid var(--line);border-bottom:1px solid var(--line);color:var(--muted);font-size:.82rem}
.context-strip b{color:var(--ink)}
.legend3d{display:flex;align-items:center;gap:.6rem;flex-wrap:wrap;font-size:.8rem;color:var(--muted);margin:.5rem 0 .2rem}
.legend3d .lt{font-weight:700;color:var(--ink)}
.legend3d .bar{display:inline-block;width:180px;height:10px;border-radius:5px;border:1px solid var(--line)}
.chip{display:inline-flex;align-items:center;gap:.4rem;margin:.2rem .9rem .2rem 0;font-size:.86rem;color:var(--ink)}
.chip i{display:inline-block;width:14px;height:14px;border-radius:3px}
@media (max-width:800px){.block-container{padding:1.2rem .8rem 2rem}h1{font-size:1.8rem!important}.kpi .v{font-size:1.1rem}}
</style>"""
def kpi(col,v,l,c=CY): col.markdown(f"<div class='kpi'><div class='v' style='color:{c}'>{v}</div><div class='l'>{l}</div></div>",unsafe_allow_html=True)
def signal(t): st.markdown(f"<div class='sig'>{t}</div>",unsafe_allow_html=True)
def warn(t): st.markdown(f"<div class='warn'><b>Point de vigilance</b><br>{t}</div>",unsafe_allow_html=True)
def head(kick,title,sub=None):
    st.markdown(f"<div class='kick'>{kick}</div>",unsafe_allow_html=True); st.title(title)
    if sub: st.caption(sub)
def style(fig,h=380,legend=True):
    fig.update_layout(height=h,paper_bgcolor='rgba(0,0,0,0)',plot_bgcolor='rgba(255,255,255,.48)',font=dict(color='#10243D',size=13),margin=dict(l=10,r=10,t=48,b=10),showlegend=legend,legend=dict(orientation='h',y=-0.18),
        title=dict(font=dict(color='#10243D',size=16)),xaxis=dict(gridcolor='#D7E2EC',zerolinecolor='#B7C8D6',linecolor='#B7C8D6'),yaxis=dict(gridcolor='#D7E2EC',zerolinecolor='#B7C8D6',linecolor='#B7C8D6'),hoverlabel=dict(bgcolor='#10243D',font=dict(color='#FFFFFF')))
    return fig
def csv_btn(df,name,key): st.download_button('Exporter les données CSV',df.to_csv(index=False).encode('utf-8-sig'),name,'text/csv',key=key)
