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
# ---------------------------------------------------------------------------
# Interface : gabarit aligné sur le portail analyse.geoportail.gouv.tg
# (bs4Dash / AdminLTE : menu latéral blanc, cartes blanches arrondies,
#  KPI pastel, bandeau titre + bouton « Détails », police Century Gothic).
# ---------------------------------------------------------------------------
FONT="'Century Gothic','CenturyGothic','AppleGothic','Questrial',sans-serif"
TEAL='#005566'            # couleur d'action du portail (boutons, icônes KPI)
HERO='linear-gradient(90deg,#006A4F 0%,#1879C2 100%)'
# Fonds pastel des cartes KPI, par thématique (même logique que le portail).
PASTEL={'bleu':'#DBEAFE','eau':'#D4F0EE','peche':'#FFE5CF','jaune':'#FFF3CD','vert':'#D1E7DD',
        'rose':'#F8D7DA','gris':'#E9ECEF','violet':'#EDE9FE','ambre':'#FEF3C7','ciel':'#E0F2FE'}
ESRI_SAT='https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}'
CSS=f"""<style>
@import url('https://cdnjs.cloudflare.com/ajax/libs/font-awesome/6.5.2/css/all.min.css');
@import url('https://fonts.googleapis.com/css2?family=Questrial&display=swap');
:root{{--ink:#1A202C;--txt:#212529;--muted:#4A5568;--line:#DEE2E6;--teal:{TEAL};--bg:#F4F6F9}}
html,body,.stApp,[data-testid=stSidebar],button,input,textarea,select,.stMarkdown,p,li,label,h1,h2,h3,h4,h5,h6{{font-family:{FONT}!important}}
.stApp{{background:var(--bg);color:var(--txt)}}
[data-testid=stHeader]{{background:#FFFFFF;border-bottom:1px solid var(--line);height:3rem}}
.block-container{{padding:3.6rem 1.1rem 0;max-width:100%}}
h1,h2,h3,h4,h5{{color:var(--ink)!important;letter-spacing:0!important}}
/* ---- menu latéral ---- */
[data-testid=stSidebar]{{background:#FFFFFF;box-shadow:0 14px 28px rgba(0,0,0,.25),0 10px 10px rgba(0,0,0,.22);border-right:0}}
[data-testid=stSidebar] [data-testid=stSidebarContent]{{padding-top:0}}
[data-testid=stSidebarUserContent]{{padding:0 .5rem 1rem}}
[data-testid=stSidebarHeader]{{height:0!important;min-height:0!important;padding:0!important;margin:0!important}}
[data-testid=stLogoSpacer]{{display:none}}
.htable{{width:100%;border-collapse:collapse;font-size:.8rem}}.htable th{{text-align:left;font-weight:700;color:var(--muted);font-size:.72rem;text-transform:uppercase;letter-spacing:.3px;padding:.45rem .5rem;border-bottom:2px solid var(--line)}}
.htable td{{padding:.5rem;border-bottom:1px solid var(--line);vertical-align:top;line-height:1.35;overflow-wrap:anywhere}}.htable tr:last-child td{{border-bottom:0}}.htable td:first-child{{font-weight:600;color:#1A202C;white-space:nowrap}}
.anlist>div{{padding:.45rem 0;border-bottom:1px solid var(--line)}}.anlist>div:last-child{{border-bottom:0}}
.anlist b{{display:block;font-size:.8rem;font-weight:600;color:#1A202C;line-height:1.25}}.anlist span{{font-size:.76rem;color:#C2410C;font-weight:600}}
/* boutons de l'accueil : ne pas les laisser en gris pendant le chargement d'une autre page */
.st-key-cta1 [data-stale=true],.st-key-cta2 [data-stale=true],[data-stale=true]:has(.st-key-cta1),[data-stale=true]:has(.st-key-cta2),[data-stale=true].st-key-cta1,[data-stale=true].st-key-cta2{{display:none!important}}
[data-testid=stSidebarUserContent]{{padding-top:0!important}}
.brand{{display:flex;align-items:center;gap:.75rem;padding:1.1rem .9rem 1rem;margin:0 -.5rem .7rem;border-bottom:1px solid var(--line);
  background:linear-gradient(180deg,#FFFFFF 0%,#F7FAFC 100%)}}
.brand img{{height:62px;width:auto;flex:none;filter:drop-shadow(0 2px 3px rgba(215,25,60,.25))}}
.brand .bt{{min-width:0}}
.brand .org{{font-size:1.32rem;font-weight:800;color:#1A202C;line-height:1.05;letter-spacing:-.2px}}
.brand .org em{{font-style:normal;color:#D7193C}}
.brand .app{{font-size:.74rem;font-weight:700;color:{TEAL};text-transform:uppercase;letter-spacing:.5px;margin-top:.32rem;line-height:1.2}}
.brand .def{{font-size:.7rem;color:#6C757D;margin-top:.15rem;line-height:1.2}}
[data-testid=stSidebar] [data-testid=stRadio]>label{{display:none}}
[data-testid=stSidebar] [role=radiogroup]{{gap:2px}}
[data-testid=stSidebar] [role=radiogroup] label{{width:100%;padding:9px 13px;border-radius:4px;margin:0;cursor:pointer}}
[data-testid=stSidebar] [role=radiogroup] label>div:first-child,[data-testid=stSidebar] [role=radiogroup] label>div>div:first-child:not([data-testid]){{display:none}}
[data-testid=stSidebar] [role=radiogroup] label p{{font-size:14.5px;color:#000;line-height:1.25}}
[data-testid=stSidebar] [role=radiogroup] label:hover{{background:#F1F5F9}}
[data-testid=stSidebar] [role=radiogroup] label:has(input:checked){{background:#DCFCE7}}
[data-testid=stSidebar] [role=radiogroup] label:has(input:checked) p{{font-weight:700}}
[data-testid=stSidebar] .stCaption,[data-testid=stSidebar] small{{color:#6C757D!important}}
/* ---- barre d'en-tête ---- */
.st-key-topbar{{background:#FFFFFF;border:1px solid var(--line);border-radius:12px;padding:.45rem .7rem;margin-bottom:.55rem}}
.st-key-topbar [data-testid=stMultiSelect] label{{display:none}}
.topctx{{font-size:.78rem;color:var(--muted);line-height:1.35}}
.st-key-topbar [data-testid=stPopover] button{{white-space:nowrap;padding-left:.5rem!important;padding-right:.5rem!important}}
/* ---- cartes blanches (gabarit .card du portail) ---- */
[class*="st-key-card"]{{background:#FFFFFF;border-radius:16px;box-shadow:0 0 2rem -1rem rgba(0,0,0,.18),0 2px 6px rgba(0,0,0,.05);padding:.7rem .8rem;border:0}}
.st-key-titlebox{{background:#FFFFFF;border-radius:12px;box-shadow:0 4px 6px -1px rgba(0,0,0,.05);padding:.45rem .7rem;margin-bottom:.45rem}}
.ttl{{font-size:22px;font-weight:800;color:var(--ink);line-height:1.2}}
.sub{{font-size:14px;font-weight:500;color:var(--muted);margin-top:2px}}
.st-key-titlebox button,.st-key-hero button{{background:{TEAL}!important;color:#FFFFFF!important;border:0!important;border-radius:8px!important;font-weight:600!important;box-shadow:0 2px 4px rgba(0,0,0,.1);transition:all .2s ease}}
.st-key-titlebox button p,.st-key-hero button p{{color:#FFFFFF!important;font-weight:600!important}}
.st-key-titlebox button:hover,.st-key-hero button:hover{{transform:translateY(-1px);box-shadow:0 4px 12px rgba(0,0,0,.2);filter:brightness(1.1)}}
.ctitle{{font-size:16px;font-weight:700;color:var(--txt);margin:0 0 .3rem}}
.cdesc{{font-size:.72rem;font-style:italic;color:#333;text-align:center;margin-top:.15rem}}
/* ---- KPI pastel ---- */
.kpi{{display:flex;justify-content:space-between;align-items:center;gap:.6rem;border-radius:12px;padding:.8rem .9rem;min-height:85px;margin-bottom:.5rem;
  box-shadow:0 4px 6px -1px rgba(0,0,0,.1),0 2px 4px -1px rgba(0,0,0,.06);transition:all .3s cubic-bezier(.4,0,.2,1);cursor:help}}
.kpi:hover{{transform:translateY(-4px) scale(1.02);box-shadow:0 20px 25px -5px rgba(0,0,0,.1),0 10px 10px -5px rgba(0,0,0,.04);filter:brightness(1.02)}}
.kpi .v{{font-weight:800;font-size:1.12rem;color:var(--ink);line-height:1.15}}
.kpi .l{{font-size:.76rem;color:var(--muted);margin-top:3px;line-height:1.3}}
.kpi i{{color:{TEAL};font-size:1.45rem;flex:none}}
/* ---- onglets, tableaux, champs ---- */
[data-testid=stTabs] [role=tablist]{{border-bottom:1px solid var(--line);gap:4px;flex-wrap:wrap}}
[data-testid=stTabs] [role=tab]{{padding:4px 10px;border-radius:4px 4px 0 0;color:#333}}
[data-testid=stTabs] [role=tab] p{{font-size:14px}}
[data-testid=stTabs] [role=tab][aria-selected=true]{{background:#BBF7D0;color:#000}}
[data-testid=stTabs] [role=tab][aria-selected=true] p{{font-weight:700}}
[data-testid=stTabs] [data-baseweb=tab-highlight],[data-testid=stTabs] .react-aria-SelectionIndicator{{display:none}}
[data-testid=stTabs] [role=tab]:hover{{background:#E9ECEF}}
[data-testid=stDataFrame]{{font-size:11px}}
[data-testid=stWidgetLabel] p{{font-size:12.5px!important;color:var(--txt)}}
.stButton>button,[data-testid=stDownloadButton] button,[data-testid=stPopover] button{{border-radius:8px}}
/* ---- encadrés ---- */
.sig{{border-left:4px solid {TEAL};background:#F8FAFC;padding:9px 13px;border-radius:0 8px 8px 0;margin:.5rem 0;color:var(--txt);font-size:.86rem}}
.warn{{border-left:4px solid #FACC15;background:#FFFBEB;padding:8px 12px;border-radius:0 8px 8px 0;font-size:.8rem;margin:.45rem 0;color:#5E460D}}
.tour{{background:#DCFCE7;border:1px solid #86EFAC;border-radius:10px;padding:10px 15px;margin-bottom:.6rem;color:var(--ink)}}
/* ---- accueil ---- */
.hero{{background:{HERO};border-radius:20px;padding:40px;color:#FFFFFF;text-align:center}}
.hero i.big{{font-size:2.6rem;margin-bottom:.6rem}}
.hero h1{{color:#FFFFFF!important;font-size:2.2rem!important;font-weight:800;margin:.2rem 0}}
.hero .s1{{font-size:1.05rem;opacity:.95}} .hero .s2{{font-size:.95rem;opacity:.9;max-width:860px;margin:.7rem auto 1.1rem}}
.pill{{display:inline-block;background:rgba(255,255,255,.18);border:1px solid rgba(255,255,255,.3);border-radius:999px;padding:.4rem 1rem;margin:.2rem;font-size:.85rem}}
.hsec{{text-align:center;font-size:1.45rem;font-weight:700;color:var(--ink);margin:1.6rem 0 .8rem}}
.stat{{background:#FFFFFF;border-radius:14px;padding:1.2rem;text-align:center;box-shadow:0 2px 8px rgba(0,0,0,.05);height:100%}}
.stat i{{font-size:1.5rem;color:#111}} .stat .n{{font-size:2rem;font-weight:800;margin:.35rem 0}} .stat .t{{font-size:.85rem;color:#333}}
.feat{{border-radius:14px;padding:1.3rem;text-align:center;height:100%}}
.feat i{{font-size:1.7rem;color:#00694F}} .feat b{{display:block;font-size:1.05rem;margin:.5rem 0 .4rem}} .feat p{{font-size:.8rem;color:#444;margin:0}}
.steps{{background:#EEF6FF;border-radius:16px;padding:1.2rem 1.4rem}}
.stepc{{display:flex;gap:.9rem;align-items:center;background:#FFFFFF;border-left:4px solid #FACC15;border-radius:10px;padding:.75rem 1rem;margin:.55rem 0;box-shadow:0 2px 6px rgba(0,0,0,.06)}}
.stepc .num{{flex:none;width:30px;height:30px;border-radius:50%;background:#00694F;color:#FFFFFF;display:flex;align-items:center;justify-content:center;font-weight:700}}
.stepc b{{display:block;font-size:.9rem}} .stepc span{{font-size:.8rem;color:#444}}
.about{{background:#FFFFFF;border-radius:16px;padding:1.3rem 1.5rem;box-shadow:0 2px 8px rgba(0,0,0,.05)}}
.help{{background:{HERO};border-radius:16px;padding:1.5rem;color:#FFFFFF;text-align:center;margin-top:1rem}}
.help a{{color:#FFFFFF!important;text-decoration:none;margin:0 1.2rem;font-size:.85rem}}
.foot{{display:flex;justify-content:space-between;background:#FFFFFF;color:#869099;font-size:.85rem;padding:1rem;margin:1.2rem -1.1rem 0;border-top:1px solid var(--line)}}
.legend3d{{display:flex;align-items:center;gap:.6rem;flex-wrap:wrap;font-size:.78rem;color:var(--muted);margin:.4rem 0 .1rem}}
.legend3d .lt{{font-weight:700;color:var(--ink)}}
.legend3d .bar{{display:inline-block;width:160px;height:10px;border-radius:5px;border:1px solid var(--line)}}
.chip{{display:inline-flex;align-items:center;gap:.4rem;margin:.2rem .9rem .2rem 0;font-size:.86rem;color:var(--ink)}}
.chip i{{display:inline-block;width:14px;height:14px;border-radius:3px}}
@media (max-width:900px){{.block-container{{padding:3.6rem .6rem 0}}.hero{{padding:24px}}.hero h1{{font-size:1.6rem!important}}}}
/* ================= couche « wow » : mouvements, profondeur, chiffres animés ================= */
@property --n{{syntax:'<integer>';initial-value:0;inherits:false}}
.cnt{{--n:var(--to);counter-reset:n var(--n);animation:cnt 1.9s cubic-bezier(.16,1,.3,1) both}}
.cnt::after{{content:counter(n)}} .cnt.z::after{{content:counter(n,decimal-leading-zero)}}
@keyframes cnt{{from{{--n:0}}}}
.sr{{position:absolute;width:1px;height:1px;overflow:hidden;clip:rect(0 0 0 0);white-space:nowrap}}
@keyframes rise{{from{{opacity:0;transform:translateY(18px)}}to{{opacity:1;transform:none}}}}
.kpi,.stat,.feat,.stepc,.about,.help,.st-key-titlebox,[class*="st-key-card"]{{animation:rise .8s cubic-bezier(.16,1,.3,1) both}}
[data-testid=stColumn]:nth-child(2) :is(.stat,.feat),[data-testid=stElementContainer]:nth-child(2) .kpi,[data-testid=stElementContainer]:nth-child(2) .stepc{{animation-delay:.08s}}
[data-testid=stColumn]:nth-child(3) :is(.stat,.feat),[data-testid=stElementContainer]:nth-child(3) .kpi{{animation-delay:.16s}}
[data-testid=stColumn]:nth-child(4) :is(.stat,.feat),[data-testid=stElementContainer]:nth-child(4) .kpi{{animation-delay:.24s}}
[data-testid=stElementContainer]:nth-child(5) .kpi{{animation-delay:.32s}}
[data-testid=stColumn]:nth-child(2)>div>[class*="st-key-card"],[data-testid=stColumn]:nth-child(2) [class*="st-key-card"]{{animation-delay:.12s}}
[data-testid=stColumn]:nth-child(3) [class*="st-key-card"]{{animation-delay:.22s}}
[class*="st-key-card"]{{transition:box-shadow .35s ease,transform .35s ease}}
[class*="st-key-card"]:hover{{box-shadow:0 18px 40px -18px rgba(0,85,102,.35),0 2px 6px rgba(0,0,0,.05)}}
.kpi{{position:relative;overflow:hidden}}
.kpi::after{{content:'';position:absolute;top:0;left:-60%;width:40%;height:100%;background:linear-gradient(100deg,transparent,rgba(255,255,255,.65),transparent);transform:skewX(-18deg);transition:left .7s ease}}
.kpi:hover::after{{left:130%}}
.kpi i{{transition:transform .4s cubic-bezier(.34,1.56,.64,1)}} .kpi:hover i{{transform:scale(1.18) rotate(-6deg)}}
.st-key-titlebox{{position:relative;overflow:hidden;padding-left:1.05rem!important}}
.st-key-titlebox::before{{content:'';position:absolute;left:0;top:0;bottom:0;width:5px;background:linear-gradient(180deg,#10B981,#1879C2,#10B981);background-size:100% 300%;animation:flow 6s linear infinite}}
[data-testid=stSidebar] [role=radiogroup] label{{transition:background .25s ease,box-shadow .25s ease,transform .25s ease}}
[data-testid=stSidebar] [role=radiogroup] label:hover{{transform:translateX(3px)}}
[data-testid=stSidebar] [role=radiogroup] label:has(input:checked){{box-shadow:inset 4px 0 0 #16A34A}}
/* ---- bandeau d'accueil vivant ---- */
@keyframes flow{{0%{{background-position:0% 50%}}50%{{background-position:100% 50%}}100%{{background-position:0% 50%}}}}
@keyframes orb{{0%,100%{{transform:translate(0,0) scale(1)}}50%{{transform:translate(40px,-30px) scale(1.15)}}}}
.st-key-herobox{{position:relative;overflow:hidden;border-radius:24px;padding:26px 30px 20px!important;color:#FFFFFF;
  background:linear-gradient(125deg,#003D2E,#006A4F 28%,#0B7F86 55%,#1879C2 80%,#0E4C8A);background-size:260% 260%;animation:flow 18s ease infinite;
  box-shadow:0 30px 60px -20px rgba(0,85,102,.55),inset 0 1px 0 rgba(255,255,255,.15)}}
.st-key-herobox::before,.st-key-herobox::after{{content:'';position:absolute;border-radius:50%;filter:blur(50px);pointer-events:none;animation:orb 14s ease-in-out infinite}}
.st-key-herobox::before{{width:420px;height:420px;left:-120px;top:-160px;background:rgba(52,211,153,.35)}}
.st-key-herobox::after{{width:380px;height:380px;right:-100px;bottom:-180px;background:rgba(59,130,246,.40);animation-delay:-7s}}
.st-key-herobox>div{{position:relative;z-index:1}}
.htxt .eyebrow{{white-space:nowrap;display:inline-flex;align-items:center;gap:.5rem;background:rgba(255,255,255,.14);border:1px solid rgba(255,255,255,.28);border-radius:999px;padding:.32rem .9rem;font-size:.78rem;letter-spacing:.3px}}
.htxt .eyebrow .dot{{width:8px;height:8px;border-radius:50%;background:#34D399;box-shadow:0 0 0 0 rgba(52,211,153,.8);animation:dot 1.8s infinite}}
@keyframes dot{{0%{{box-shadow:0 0 0 0 rgba(52,211,153,.8)}}70%{{box-shadow:0 0 0 10px rgba(52,211,153,0)}}100%{{box-shadow:0 0 0 0 rgba(52,211,153,0)}}}}
.htxt h1{{color:#FFFFFF!important;font-size:2.75rem!important;font-weight:800;line-height:1.08;margin:.9rem 0 .5rem!important;padding:0!important}}
.htxt h1 em{{font-style:normal;background:linear-gradient(90deg,#FDE68A,#6EE7B7,#93C5FD,#FDE68A);background-size:300% 100%;-webkit-background-clip:text;background-clip:text;color:transparent;animation:flow 8s linear infinite}}
.htxt .lead{{font-size:1rem;opacity:.93;line-height:1.55;max-width:560px}}
.htxt .pills{{margin:1rem 0 .4rem}}
.htxt .mini{{display:flex;gap:.7rem 1.1rem;margin:1rem 0 .3rem;flex-wrap:wrap}}
.htxt .mini b{{display:block;font-size:1.45rem;font-weight:800;line-height:1.1;white-space:nowrap}} .htxt .mini>div>span{{font-size:.72rem;opacity:.85;display:block;max-width:150px;line-height:1.3}}
.st-key-herobox button{{border-radius:12px!important;font-weight:700!important;padding:.55rem 1rem!important;transition:all .25s ease!important}}
.st-key-herobox [class*="st-key-cta1"] button{{background:#FFFFFF!important;color:{TEAL}!important;border:0!important;box-shadow:0 10px 25px -8px rgba(0,0,0,.45)}}
.st-key-herobox [class*="st-key-cta1"] button p{{color:{TEAL}!important;font-weight:700!important}}
.st-key-herobox [class*="st-key-cta2"] button{{background:rgba(255,255,255,.12)!important;color:#FFFFFF!important;border:1px solid rgba(255,255,255,.45)!important}}
.st-key-herobox [class*="st-key-cta2"] button p{{color:#FFFFFF!important;font-weight:700!important}}
.st-key-herobox button:hover{{transform:translateY(-2px) scale(1.02)}}
.st-key-herobox iframe{{border-radius:18px}}
.stat{{transition:transform .35s ease,box-shadow .35s ease}} .stat:hover{{transform:translateY(-6px);box-shadow:0 22px 40px -18px rgba(0,85,102,.35)}}
.stat i{{background:linear-gradient(135deg,#006A4F,#1879C2);-webkit-background-clip:text;background-clip:text;color:transparent!important;font-size:1.7rem}}
.feat{{transition:transform .35s ease,box-shadow .35s ease}} .feat:hover{{transform:translateY(-6px) rotate(-.3deg);box-shadow:0 22px 40px -18px rgba(0,0,0,.25)}}
@media (prefers-reduced-motion:reduce){{*,*::before,*::after{{animation:none!important;transition:none!important}}}}
@media (max-width:900px){{.htxt h1{{font-size:1.9rem!important}}}}
</style>"""
import re
_NUM=re.compile(r'^([+−-]?)(\d{1,4})(?:,(\d{1,2}))?')
def anim(text):
    """Chiffre qui défile de 0 à sa valeur (CSS @property, sans JavaScript) ; texte lisible par les lecteurs d'écran."""
    t=str(text); m=_NUM.match(t)
    if not m: return t
    sign,i,dec=m.groups()
    h=f"{sign}<span class='cnt' style='--to:{int(i)}' aria-hidden='true'></span>"
    if dec: h+=f",<span class='cnt{' z' if len(dec)==2 else ''}' style='--to:{int(dec)}' aria-hidden='true'></span>"
    return f"<span class='sr'>{t}</span><span aria-hidden='true'>{h}{t[m.end():]}</span>"
def kpi(col,v,l,icon='fa-chart-simple',bg=PASTEL['bleu'],tip=''):
    """Carte KPI pastel du portail : valeur + libellé à gauche, icône à droite."""
    col.markdown(f"<div class='kpi' style='background:{bg}' title='{tip}'><div><div class='v'>{anim(v)}</div><div class='l'>{l}</div></div><i class='fas {icon}'></i></div>",unsafe_allow_html=True)
def ctitle(t,where=st): where.markdown(f"<div class='ctitle'>{t}</div>",unsafe_allow_html=True)
def cdesc(t,where=st): where.markdown(f"<div class='cdesc'>{t}</div>",unsafe_allow_html=True)
def signal(t,where=st): where.markdown(f"<div class='sig'>{t}</div>",unsafe_allow_html=True)
def warn(t,where=st): where.markdown(f"<div class='warn'><b>Point de vigilance</b><br>{t}</div>",unsafe_allow_html=True)
def title_box(title,sub,on_details=None,key='details'):
    """Bandeau titre du portail : titre, sous-titre (thématique), bouton « Détails »."""
    with st.container(key='titlebox'):
        a,b=st.columns([9,1.2],vertical_alignment='center')
        a.markdown(f"<div class='ttl'>{title}</div><div class='sub'>{sub}</div>",unsafe_allow_html=True)
        if on_details is not None and b.button('Détails',icon=':material/info:',key=key,width='stretch'): on_details()
def style(fig,h=380,legend=True):
    fig.update_layout(height=h,paper_bgcolor='rgba(0,0,0,0)',plot_bgcolor='#FFFFFF',font=dict(family=FONT.replace("'",''),color='#212529',size=12),
        margin=dict(l=6,r=6,t=34,b=6),showlegend=legend,legend=dict(orientation='h',yanchor='bottom',y=1.02,x=0,xanchor='left',font=dict(size=11),title=dict(side='left')),
        title=dict(font=dict(color='#1A202C',size=14)),xaxis=dict(gridcolor='#EEF1F4',zerolinecolor='#DEE2E6',linecolor='#DEE2E6'),
        yaxis=dict(gridcolor='#EEF1F4',zerolinecolor='#DEE2E6',linecolor='#DEE2E6'),hoverlabel=dict(bgcolor='#FFFFFF',bordercolor=TEAL,font=dict(color='#1A202C',family=FONT.replace("'",''))))
    return fig
def basemap(fig,fond):
    """Fond « Satellite » (imagerie Esri, comme le portail) ou « Plan » (Carto clair)."""
    if fond=='Satellite':
        fig.update_layout(map_style='white-bg',map_layers=[dict(below='traces',sourcetype='raster',sourceattribution='Esri World Imagery',source=[ESRI_SAT])])
    else:
        fig.update_layout(map_style='carto-positron',map_layers=[])
    return fig
def csv_btn(df,name,key,where=st): where.download_button('Exporter CSV',df.to_csv(index=False).encode('utf-8-sig'),name,'text/csv',key=key,icon=':material/download:')
def footer(): st.markdown("<div class='foot'><span>Données ouvertes du Togo · Data Challenge Togo AI Lab</span><span>Décembre 2026</span></div>",unsafe_allow_html=True)
