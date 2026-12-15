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
@st.cache_resource(show_spinner=False)   # données en lecture seule : partagées sans copie (la copie coûtait ~1 s par page)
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
    for feature in features: feature['geometry']=simplify_geometry(feature['geometry'])
    return boundaries


def _rdp_geo(points,tol):
    """Douglas-Peucker : garde les sommets qui s'écartent de plus de `tol` degrés du tracé simplifié."""
    if len(points)<3: return points
    a=np.asarray(points,dtype=float); keep=np.zeros(len(a),bool); keep[[0,-1]]=True; stack=[(0,len(a)-1)]
    while stack:
        i,j=stack.pop()
        if j<=i+1: continue
        p,q=a[i],a[j]; seg=q-p; L=np.hypot(*seg); m=a[i+1:j]
        d=np.abs(seg[0]*(m[:,1]-p[1])-seg[1]*(m[:,0]-p[0]))/L if L>0 else np.hypot(*(m-p).T)
        k=int(np.argmax(d))
        if d[k]>tol: keep[i+1+k]=True; stack+= [(i,i+1+k),(i+1+k,j)]
    return [[round(x,4),round(y,4)] for x,y in a[keep]]
def simplify_geometry(geom,tol=.0015):
    """Contours allégés (~150 m de tolérance, invisible à l'échelle du pays) : cartes plus rapides à envoyer et à dessiner."""
    def ring(r):
        s=_rdp_geo(r,tol)
        return s if len(s)>=4 else [[round(x,4),round(y,4)] for x,y in r]
    if geom['type']=='Polygon': return {'type':'Polygon','coordinates':[ring(r) for r in geom['coordinates']]}
    if geom['type']=='MultiPolygon': return {'type':'MultiPolygon','coordinates':[[ring(r) for r in poly] for poly in geom['coordinates']]}
    return geom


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
@import url('https://fonts.googleapis.com/css2?family=Questrial&family=Poppins:wght@700;800&display=swap');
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
.st-key-navfx{{position:absolute!important;width:0;height:0;overflow:hidden;opacity:0;pointer-events:none}}
/* téléphone : chiffres clés de l'accueil en 2 × 2, barre d'outils Plotly masquée (elle couvre les légendes, inutile au doigt) */
@media (max-width:640px){{
 .st-key-homekpi [data-testid=stHorizontalBlock]{{flex-wrap:wrap!important;flex-direction:row!important;gap:.6rem!important}}
 .st-key-homekpi [data-testid=stColumn]{{flex:1 1 calc(50% - .6rem)!important;min-width:calc(50% - .6rem)!important;width:calc(50% - .6rem)!important}}
 .stPlotlyChart .modebar-container{{display:none!important}}
}}
.htable{{width:100%;border-collapse:collapse;font-size:.8rem}}.htable th{{text-align:left;font-weight:700;color:var(--muted);font-size:.72rem;text-transform:uppercase;letter-spacing:.3px;padding:.45rem .5rem;border-bottom:2px solid var(--line)}}
.htable td{{padding:.5rem;border-bottom:1px solid var(--line);vertical-align:top;line-height:1.35;overflow-wrap:anywhere}}.htable tr:last-child td{{border-bottom:0}}.htable td:first-child{{font-weight:600;color:#1A202C;white-space:nowrap}}
.anlist>div{{padding:.45rem 0;border-bottom:1px solid var(--line)}}.anlist>div:last-child{{border-bottom:0}}
.anlist b{{display:block;font-size:.8rem;font-weight:600;color:#1A202C;line-height:1.25}}.anlist span{{font-size:.76rem;color:#C2410C;font-weight:600}}
/* boutons de l'accueil : ne pas les laisser en gris pendant le chargement d'une autre page */
.st-key-cta1 [data-stale=true],.st-key-cta2 [data-stale=true],[data-stale=true]:has(.st-key-cta1),[data-stale=true]:has(.st-key-cta2),[data-stale=true].st-key-cta1,[data-stale=true].st-key-cta2{{display:none!important}}
[data-testid=stSidebarUserContent]{{padding-top:0!important}}
/* ---- menu latéral : gabarit du portail analyse.geoportail.gouv.tg (bs4Dash / AdminLTE 3) ----
   .brand-link : logo à gauche, max 50 px ; .nav-link : flex, gap 8 px, padding 10px 15px, Century Gothic 15 px, noir ;
   icône 16 px sur 20 px ; actif #dcfce7 + gras ; survol #bbf7d0 + 600 ; coins .25rem (nav-pills). */
.brand{{display:flex;align-items:center;gap:.65rem;padding:.95rem .35rem .85rem;margin:0 -.5rem .6rem;border-bottom:1px solid #DEE2E6}}
.brand img{{max-height:50px;width:auto;flex:none;object-fit:contain}}
.brand .bt{{min-width:0;font-family:'Poppins','Century Gothic',sans-serif!important;font-weight:800;font-size:1.06rem;line-height:1.08;
  color:#000;text-transform:uppercase;letter-spacing:.2px}}
.brand .bt small{{display:block;font-family:{FONT}!important;font-weight:400;font-size:.68rem;text-transform:none;letter-spacing:0;color:#6C757D;margin-top:.3rem}}
[data-testid=stSidebar] [data-testid=stRadio]>label{{display:none}}
[data-testid=stSidebar] [role=radiogroup]{{gap:0}}
[data-testid=stSidebar] [role=radiogroup] label{{width:100%;display:flex;align-items:center;padding:10px 15px!important;border-radius:.25rem;margin:0 0 .2rem;cursor:pointer;
  border:none;box-shadow:none;transition:background-color .15s ease}}
/* on masque le rond du bouton radio, jamais le libellé (la structure du DOM change selon la version de Streamlit) */
[data-testid=stSidebar] [role=radiogroup] label>div:first-child:not(:has([data-testid=stMarkdownContainer])),
[data-testid=stSidebar] [role=radiogroup] label div:not([data-testid]):has(+ [data-testid=stMarkdownContainer]){{display:none}}
[data-testid=stSidebar] [role=radiogroup] label p{{font-family:'Century Gothic',sans-serif!important;font-size:15px!important;color:#000;line-height:1.2!important;
  margin:0!important;white-space:normal;display:flex;align-items:center;gap:8px}}
[data-testid=stSidebar] [role=radiogroup] label p span[role=img]{{font-size:16px!important;width:20px;text-align:center;flex:none;vertical-align:middle!important}}
[data-testid=stSidebar] [role=radiogroup] label:hover{{background:#BBF7D0}}
[data-testid=stSidebar] [role=radiogroup] label:hover p{{font-weight:600}}
[data-testid=stSidebar] [role=radiogroup] label:has(input:checked){{background:#DCFCE7}}
[data-testid=stSidebar] [role=radiogroup] label:has(input:checked) p{{font-weight:700}}
[data-testid=stSidebar] .stCaption,[data-testid=stSidebar] small{{color:#6C757D!important}}
.sbfoot{{margin:1rem -.5rem 0;padding:.8rem .9rem 0;border-top:1px solid #DEE2E6;font-size:.72rem;color:#6C757D;line-height:1.45}}
.sbfoot b{{color:#343A40}}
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
# ---------------------------------------------------------------------------
# Couche 2 : contours des graphiques, nouvel accueil, écran de premier chargement.
# Chaîne brute (pas de f-string) : les accolades CSS restent simples.
# ---------------------------------------------------------------------------
CSS+="""<style>
/* ================= contours des cartes et des graphiques ================= */
[class*="st-key-card"]{position:relative;border:1px solid #E3E9F1!important;border-radius:18px!important;padding:.85rem .95rem .8rem!important;
  box-shadow:0 1px 2px rgba(16,24,40,.04),0 14px 34px -22px rgba(15,45,80,.30)!important}
[class*="st-key-card"]::before{content:'';position:absolute;top:-1px;left:24px;right:24px;height:3px;border-radius:0 0 6px 6px;
  background:linear-gradient(90deg,#10B981,#0EA5E9 50%,#6366F1);opacity:.45;transition:opacity .35s ease,left .35s ease,right .35s ease}
[class*="st-key-card"]:hover::before{opacity:1;left:14px;right:14px}
[class*="st-key-card"]:hover{border-color:#D3DEEA!important}
.ctitle{display:flex;align-items:center;gap:.55rem;padding:0 0 .5rem;margin:0 0 .65rem;border-bottom:1px solid #EEF2F7;line-height:1.3}
.ctitle::before{content:'';flex:none;width:4px;height:17px;border-radius:3px;background:linear-gradient(180deg,#10B981,#1879C2)}
[data-testid=stPlotlyChart]{border:1px solid #E8EDF4;border-radius:14px;background:linear-gradient(180deg,#FFFFFF 0%,#FAFCFE 100%);
  padding:8px 6px 4px;overflow:hidden;box-shadow:inset 0 1px 0 #FFFFFF,0 1px 2px rgba(16,24,40,.03);transition:border-color .3s ease,box-shadow .3s ease}
[data-testid=stPlotlyChart]:hover{border-color:#CFDCEA;box-shadow:0 8px 22px -16px rgba(15,45,80,.35)}
[data-testid=stPlotlyChart]:has(.maplibregl-map,.mapboxgl-map){padding:0;background:#0B1622;border-color:#D8E1EC}
[class*="st-key-card"] iframe{border-radius:14px;border:1px solid #E3E9F1}
[data-testid=stDataFrame]{border-radius:12px;overflow:hidden;box-shadow:0 0 0 1px #E8EDF4}
.kpi{border:1px solid rgba(15,23,42,.06)}
.modebar-container{opacity:.55;transition:opacity .2s}.modebar-container:hover{opacity:1}

/* ================= accueil ================= */
.st-key-herobox{padding:34px 34px 70px!important}
.htxt .lead{max-width:600px}
.htxt .src{display:flex;flex-wrap:wrap;gap:.35rem .5rem;margin-top:1.05rem;font-size:.72rem;opacity:.85;align-items:center}
.htxt .src b{font-weight:700;letter-spacing:.6px;text-transform:uppercase;font-size:.66rem;opacity:.8;margin-right:.2rem}
.htxt .src span{border:1px solid rgba(255,255,255,.25);border-radius:6px;padding:.12rem .45rem;background:rgba(255,255,255,.06)}
.heroframe{position:relative}
.st-key-herobox [data-testid=stColumn]:last-child iframe{border-radius:20px;box-shadow:0 30px 60px -25px rgba(0,0,0,.55),0 0 0 1px rgba(255,255,255,.14)}
/* ruban de chiffres clés qui chevauche le bandeau */
.st-key-homekpi{margin-top:-58px;position:relative;z-index:3;padding:0 18px}
.hk{position:relative;background:rgba(255,255,255,.96);border:1px solid #E3E9F1;border-radius:18px;padding:1rem 1.05rem .9rem;height:100%;
  box-shadow:0 24px 44px -26px rgba(8,40,70,.45),0 2px 6px rgba(16,24,40,.05);overflow:hidden;animation:rise .9s cubic-bezier(.16,1,.3,1) both;transition:transform .35s ease,box-shadow .35s ease}
.hk:hover{transform:translateY(-5px);box-shadow:0 30px 50px -26px rgba(8,40,70,.55)}
.hk .top{display:flex;align-items:center;justify-content:space-between;gap:.5rem}
.hk .ic{width:38px;height:38px;border-radius:12px;display:flex;align-items:center;justify-content:center;font-size:1rem;color:#FFFFFF;flex:none;
  box-shadow:0 8px 16px -8px var(--c)}
.hk .tag{font-size:.66rem;font-weight:700;letter-spacing:.5px;text-transform:uppercase;color:#64748B}
.hk .n{font-size:1.85rem;font-weight:800;color:#0F172A;line-height:1.05;margin:.7rem 0 .15rem;white-space:nowrap}
.hk .n small{font-size:.95rem;font-weight:700;color:#475569;margin-left:.15rem}
.hk .t{font-size:.78rem;color:#475569;line-height:1.35}
.hk .delta{display:inline-block;margin-top:.45rem;font-size:.7rem;font-weight:700;border-radius:999px;padding:.12rem .5rem}
.hk svg{position:absolute;right:10px;bottom:10px;opacity:.9}
.hk::after{content:'';position:absolute;left:0;right:0;bottom:0;height:3px;background:var(--c);opacity:.85}
/* en-têtes de section */
.sech{display:flex;align-items:flex-end;justify-content:space-between;gap:1rem;margin:2.3rem 0 1rem;padding:0 .2rem}
.sech .k{font-size:.72rem;font-weight:800;letter-spacing:1.6px;text-transform:uppercase;color:#0E7490;display:flex;align-items:center;gap:.5rem}
.sech .k::before{content:'';width:22px;height:2px;border-radius:2px;background:linear-gradient(90deg,#10B981,#1879C2)}
.sech h2{font-size:1.65rem!important;font-weight:800!important;margin:.3rem 0 0!important;padding:0!important;line-height:1.15;color:#0F172A!important}
.sech p{max-width:440px;font-size:.84rem;color:#64748B;margin:0;text-align:right;line-height:1.45}
/* le constat : trois écarts */
.ins{position:relative;background:#FFFFFF;border:1px solid #E3E9F1;border-radius:20px;padding:1.2rem 1.25rem 1.1rem;height:100%;overflow:hidden;
  box-shadow:0 1px 2px rgba(16,24,40,.04),0 18px 40px -30px rgba(15,45,80,.4);animation:rise .9s cubic-bezier(.16,1,.3,1) both;transition:transform .35s ease,box-shadow .35s ease}
.ins:hover{transform:translateY(-6px);box-shadow:0 28px 50px -30px rgba(15,45,80,.5)}
.ins::before{content:'';position:absolute;right:-60px;top:-60px;width:180px;height:180px;border-radius:50%;background:radial-gradient(circle,var(--s) 0%,transparent 70%)}
.ins .hd{display:flex;align-items:center;gap:.55rem;font-size:.74rem;font-weight:800;letter-spacing:.8px;text-transform:uppercase;color:var(--c)}
.ins .hd i{width:30px;height:30px;border-radius:10px;background:var(--s);display:flex;align-items:center;justify-content:center;font-size:.85rem}
.ins .big{font-size:2.6rem;font-weight:800;line-height:1;margin:.85rem 0 .35rem;color:#0F172A;letter-spacing:-.5px}
.ins .big small{font-size:1rem;color:#64748B;font-weight:700;margin-left:.3rem;letter-spacing:0}
.ins .lead{font-size:.84rem;color:#334155;line-height:1.45;min-height:3.7em}
.ins .viz{margin-top:.9rem;padding-top:.85rem;border-top:1px dashed #E2E8F0}
.bars{display:grid;grid-template-columns:auto 1fr auto;gap:.42rem .6rem;align-items:center;font-size:.76rem;color:#334155}
.bars .tr{height:8px;border-radius:99px;background:#F1F5F9;overflow:hidden}
.bars .tr i{display:block;height:100%;border-radius:99px;background:var(--c);width:var(--w);transform-origin:left;animation:grow 1.4s cubic-bezier(.16,1,.3,1) both}
.bars b{font-weight:700;color:#0F172A;font-size:.74rem}
@keyframes grow{from{transform:scaleX(0)}to{transform:scaleX(1)}}
.stack{display:flex;height:14px;border-radius:99px;overflow:hidden;box-shadow:inset 0 0 0 1px rgba(255,255,255,.4)}
.stack i{display:block;height:100%;width:var(--w);background:var(--c);border-right:2px solid #FFFFFF;animation:grow 1.3s cubic-bezier(.16,1,.3,1) both;transform-origin:left}
.stack i:last-child{border-right:0}
.leg{display:flex;flex-wrap:wrap;gap:.3rem .8rem;margin-top:.6rem;font-size:.72rem;color:#475569}
.leg span{display:inline-flex;align-items:center;gap:.3rem}.leg span::before{content:'';width:8px;height:8px;border-radius:2px;background:var(--c)}
.tags{display:flex;flex-wrap:wrap;gap:.35rem}
.tags span{font-size:.74rem;font-weight:600;color:#0E4F5C;background:#ECFEFF;border:1px solid #A5F3FC;border-radius:8px;padding:.18rem .5rem}
.tags span.no{color:#9F1239;background:#FFF1F2;border-color:#FECDD3}
/* les neuf vues */
[class*="st-key-mod"]{position:relative;background:#FFFFFF;border:1px solid #E3E9F1;border-radius:18px;padding:1rem 1.05rem .75rem!important;height:100%;
  box-shadow:0 1px 2px rgba(16,24,40,.04);transition:transform .35s cubic-bezier(.16,1,.3,1),box-shadow .35s ease,border-color .35s ease;animation:rise .8s cubic-bezier(.16,1,.3,1) both;gap:.4rem!important}
[class*="st-key-mod"]:hover{transform:translateY(-5px);border-color:#BFD3E6;box-shadow:0 26px 44px -28px rgba(15,45,80,.5)}
.md{display:flex;gap:.85rem;align-items:flex-start;min-height:92px}
.md .ic{flex:none;width:46px;height:46px;border-radius:14px;display:flex;align-items:center;justify-content:center;font-size:1.15rem;color:var(--c);background:var(--s);
  transition:transform .4s cubic-bezier(.34,1.56,.64,1)}
[class*="st-key-mod"]:hover .md .ic{transform:rotate(-8deg) scale(1.1)}
.md .no{font-size:.66rem;font-weight:800;color:#94A3B8;letter-spacing:1px}
.md b{display:block;font-size:1rem;color:#0F172A;margin:.05rem 0 .25rem;line-height:1.25}
.md p{font-size:.79rem;color:#475569;margin:0!important;line-height:1.42}
.md{padding-bottom:.55rem}
[data-testid=stMarkdownContainer]:has(>.gov),[data-testid=stMarkdownContainer]:has(>.mds),[data-testid=stMarkdownContainer]:has(>.md){margin-bottom:0!important}
.mds{padding-bottom:.3rem}
[class*="st-key-mod"] button{background:transparent!important;border:1px solid #E2E8F0!important;border-radius:10px!important;min-height:2.1rem;transition:all .25s ease!important}
[class*="st-key-mod"] button p{font-size:.8rem!important;font-weight:700!important;color:#0F766E!important}
[class*="st-key-mod"]:hover button{background:linear-gradient(90deg,#0F766E,#1879C2)!important;border-color:transparent!important}
[class*="st-key-mod"]:hover button p{color:#FFFFFF!important}
.st-key-mod1{background:linear-gradient(140deg,#03241C 0%,#064E3B 45%,#0E4C8A 100%)!important;border-color:transparent!important}
.st-key-mod1 .md b{color:#FFFFFF}.st-key-mod1 .md p{color:rgba(255,255,255,.8)}.st-key-mod1 .md .no{color:#6EE7B7}
.st-key-mod1 .md .ic{background:rgba(255,255,255,.12);color:#FDE68A}
.st-key-mod1 button{border-color:rgba(255,255,255,.3)!important}.st-key-mod1 button p{color:#FFFFFF!important}
/* mode d'emploi en frise */
.flow{position:relative;display:grid;grid-template-columns:repeat(4,1fr);gap:1rem;background:#FFFFFF;border:1px solid #E3E9F1;border-radius:20px;padding:1.5rem 1.3rem 1.3rem}
.flow::before{content:'';position:absolute;left:12%;right:12%;top:2.55rem;height:2px;background:repeating-linear-gradient(90deg,#CBD5E1 0 8px,transparent 8px 14px)}
.fs{position:relative;text-align:center;padding:0 .4rem;animation:rise .8s cubic-bezier(.16,1,.3,1) both}
.fs:nth-child(2){animation-delay:.1s}.fs:nth-child(3){animation-delay:.2s}.fs:nth-child(4){animation-delay:.3s}
.fs .num{position:relative;width:46px;height:46px;margin:0 auto .8rem;border-radius:50%;display:flex;align-items:center;justify-content:center;font-weight:800;color:#FFFFFF;
  background:linear-gradient(135deg,#059669,#1879C2);box-shadow:0 0 0 6px #FFFFFF,0 10px 20px -8px rgba(5,150,105,.6)}
.fs .num i{font-size:1rem}
.fs b{display:block;font-size:.92rem;color:#0F172A;margin-bottom:.3rem}
.fs span{font-size:.78rem;color:#475569;line-height:1.45;display:block}
/* bandeau final */
.endband{position:relative;overflow:hidden;display:grid;grid-template-columns:1.5fr 1fr;gap:2rem;align-items:center;margin-top:2.3rem;border-radius:24px;padding:2rem 2.2rem;color:#FFFFFF;
  background:radial-gradient(600px 300px at 0% 0%,rgba(16,185,129,.35),transparent 60%),radial-gradient(500px 300px at 100% 100%,rgba(59,130,246,.45),transparent 60%),#06231F}
.endband::after{content:'';position:absolute;inset:0;background-image:radial-gradient(rgba(255,255,255,.08) 1px,transparent 1px);background-size:22px 22px;pointer-events:none;
  -webkit-mask-image:linear-gradient(90deg,transparent,#000);mask-image:linear-gradient(90deg,transparent,#000)}
.endband .k{font-size:.7rem;font-weight:800;letter-spacing:1.6px;text-transform:uppercase;color:#6EE7B7}
.endband h3{color:#FFFFFF!important;font-size:1.45rem!important;font-weight:800!important;margin:.35rem 0 .55rem!important;padding:0!important}
.endband p{font-size:.88rem;line-height:1.6;opacity:.88;margin:0}
.endband .links{position:relative;z-index:1;display:flex;flex-direction:column;gap:.6rem}
.endband a{display:flex;align-items:center;gap:.75rem;color:#FFFFFF!important;text-decoration:none!important;background:rgba(255,255,255,.07);border:1px solid rgba(255,255,255,.16);
  border-radius:14px;padding:.75rem 1rem;font-size:.88rem;font-weight:600;transition:all .25s ease}
.endband a:hover{background:rgba(255,255,255,.15);transform:translateX(4px)}
.endband a i:first-child{width:32px;height:32px;border-radius:10px;background:rgba(255,255,255,.12);display:flex;align-items:center;justify-content:center}
.endband a .go{margin-left:auto;opacity:.6}
.endband a small{display:block;font-weight:400;opacity:.7;font-size:.72rem}
@media (max-width:1100px){.flow{grid-template-columns:repeat(2,1fr)}.flow::before{display:none}.endband{grid-template-columns:1fr}.sech{flex-direction:column;align-items:flex-start}.sech p{text-align:left}}

/* ================= écran de premier chargement ================= */
.st-key-splashwrap{position:absolute!important;width:0!important;height:0!important;overflow:visible!important}
.splash{position:fixed;inset:0;z-index:2147483000;display:flex;align-items:center;justify-content:center;overflow:hidden;color:#E2E8F0;
  font-family:'Century Gothic','CenturyGothic','AppleGothic','Questrial',sans-serif;
  background:radial-gradient(1100px 700px at 15% 0%,rgba(16,185,129,.20),transparent 60%),radial-gradient(900px 700px at 100% 100%,rgba(24,121,194,.28),transparent 60%),
  radial-gradient(600px 400px at 60% 40%,rgba(250,204,21,.06),transparent 70%),#040A12;
  animation:spOut 1s cubic-bezier(.7,0,.2,1) 14s forwards}
.splash::before{content:'';position:absolute;inset:-2px;background-image:radial-gradient(rgba(148,163,184,.16) 1px,transparent 1px);background-size:26px 26px;
  -webkit-mask-image:radial-gradient(ellipse at center,#000 30%,transparent 75%);mask-image:radial-gradient(ellipse at center,#000 30%,transparent 75%);animation:spGrid 22s linear infinite}
.splash .orb{position:absolute;border-radius:50%;filter:blur(70px);opacity:.55;animation:orb 12s ease-in-out infinite}
.splash .o1{width:520px;height:520px;left:-160px;top:-200px;background:#047857}
.splash .o2{width:460px;height:460px;right:-140px;bottom:-200px;background:#1D4ED8;animation-delay:-6s}
.splash .o3{width:260px;height:260px;left:38%;top:58%;background:#B45309;opacity:.25;animation-delay:-3s}
.splash .flag{position:absolute;top:0;left:0;right:0;height:4px;display:flex}
.splash .flag i{flex:1;animation:spFlag 1.2s cubic-bezier(.16,1,.3,1) both;transform-origin:left}
.splash .flag i:nth-child(1){background:#D21034;flex:.6}.splash .flag i:nth-child(2){background:#006A4E;animation-delay:.08s}.splash .flag i:nth-child(3){background:#FFCE00;animation-delay:.16s}
.splash .flag i:nth-child(4){background:#006A4E;animation-delay:.24s}.splash .flag i:nth-child(5){background:#FFCE00;animation-delay:.32s}
.splash .stage{position:relative;z-index:2;display:grid;grid-template-columns:auto minmax(320px,470px);gap:clamp(2rem,6vw,6rem);align-items:center;padding:2rem;
  animation:spIn 1s cubic-bezier(.16,1,.3,1) both}
/* carte du Togo qui se dessine puis s'allume */
.splash .mapw{position:relative;height:min(78vh,640px);aspect-ratio:205/513}
.splash .mapw::before{content:'';position:absolute;inset:8% -30%;background:radial-gradient(ellipse at 50% 60%,rgba(253,230,138,.20),transparent 62%);
  opacity:0;animation:spFade 1.6s ease 1.8s forwards}
.splash svg.tg{position:relative;width:100%;height:100%;overflow:visible}
.splash svg.tg path{fill:var(--c);fill-opacity:0;stroke:#A7F3D0;stroke-width:1.1;stroke-linejoin:round;vector-effect:non-scaling-stroke;
  stroke-dasharray:1;stroke-dashoffset:1;
  animation:spDraw .9s cubic-bezier(.65,0,.35,1) calc(.25s + var(--i) * 34ms) forwards,spFill .9s ease calc(1.45s + var(--i) * 26ms) forwards}
.splash svg.tg .lit{filter:drop-shadow(0 0 6px rgba(253,224,71,.45));opacity:0;animation:spFade 1.2s ease 2.3s forwards}
.splash svg.tg circle{transform-box:fill-box;transform-origin:center;opacity:0;animation:spPop .55s cubic-bezier(.34,1.56,.64,1) calc(2.2s + var(--j) * 9ms) forwards}
.splash svg.tg circle.t{fill:#38BDF8;stroke:#E0F2FE;stroke-width:.5;vector-effect:non-scaling-stroke}
.splash svg.tg circle.e{fill:#FBBF24;stroke:#FEF3C7;stroke-width:.5;vector-effect:non-scaling-stroke}
.splash svg.tg .halo{fill:none;stroke:#FDE68A;stroke-width:1.2;vector-effect:non-scaling-stroke;opacity:0;transform-box:fill-box;transform-origin:center;animation:spRing 2.4s ease-out 2.6s infinite}
.splash .scan{position:absolute;left:-12%;right:-12%;height:90px;top:-90px;pointer-events:none;
  background:linear-gradient(180deg,transparent,rgba(110,231,183,.16) 70%,rgba(110,231,183,.85) 99%,transparent);animation:spScan 2.1s cubic-bezier(.45,0,.55,1) .3s 1 forwards}
.splash .ptag{position:absolute;font-size:.66rem;letter-spacing:1.4px;text-transform:uppercase;color:#94A3B8;white-space:nowrap;opacity:0;animation:spFade .8s ease forwards}
.splash .ptag b{color:#E2E8F0;font-weight:700}
.splash .ptag::before{content:'';display:inline-block;width:18px;height:1px;background:#64748B;vertical-align:middle;margin-right:.45rem}
/* texte et progression */
.splash .brandl{display:flex;align-items:center;gap:.8rem;animation:spUp .9s cubic-bezier(.16,1,.3,1) .15s both}
.splash .brandl img{height:54px;filter:drop-shadow(0 0 18px rgba(215,25,60,.45))}
.splash .brandl .o{font-size:1.2rem;font-weight:800;color:#FFFFFF;line-height:1.1}.splash .brandl .o em{font-style:normal;color:#F43F5E}
.splash .brandl .s{font-size:.68rem;letter-spacing:1.4px;text-transform:uppercase;color:#94A3B8;margin-top:.2rem}
.splash h1{color:#FFFFFF!important;font-size:clamp(2rem,3.6vw,3.1rem)!important;font-weight:800!important;line-height:1.05!important;margin:1.6rem 0 .8rem!important;padding:0!important;
  letter-spacing:-.5px;animation:spUp 1s cubic-bezier(.16,1,.3,1) .3s both}
.splash h1 em{font-style:normal;background:linear-gradient(90deg,#6EE7B7,#FDE68A,#93C5FD,#6EE7B7);background-size:300% 100%;-webkit-background-clip:text;background-clip:text;color:transparent;
  animation:flow 6s linear infinite}
.splash .ld{font-size:.95rem;line-height:1.55;color:#CBD5E1;max-width:440px;animation:spUp 1s cubic-bezier(.16,1,.3,1) .45s both}
.splash ul.spsteps{list-style:none;margin:1.6rem 0 1.4rem;padding:0;display:flex;flex-direction:column;gap:.65rem}
.splash ul.spsteps li{display:flex;align-items:center;gap:.75rem;font-size:.84rem;color:#E2E8F0;opacity:0;animation:spUp .6s cubic-bezier(.16,1,.3,1) var(--d) forwards}
.splash ul.spsteps li small{display:block;color:#64748B;font-size:.72rem;margin-top:.05rem}
.splash .stt{position:relative;flex:none;width:24px;height:24px}
.splash .stt .sp{position:absolute;inset:0;border-radius:50%;border:2px solid rgba(148,163,184,.25);border-top-color:#6EE7B7;
  animation:spSpin .7s linear infinite,spHide 0s linear calc(var(--d) + .75s) forwards}
.splash .stt .ok{position:absolute;inset:0;border-radius:50%;background:linear-gradient(135deg,#10B981,#0EA5E9);color:#04140F;font-size:.7rem;display:flex;align-items:center;justify-content:center;
  transform:scale(0);animation:spPop .45s cubic-bezier(.34,1.56,.64,1) calc(var(--d) + .75s) forwards;box-shadow:0 0 16px rgba(16,185,129,.55)}
.splash .bar{position:relative;height:6px;border-radius:99px;background:rgba(148,163,184,.16);overflow:hidden;animation:spUp .8s cubic-bezier(.16,1,.3,1) .5s both}
.splash .bar i{position:absolute;inset:0;border-radius:99px;background:linear-gradient(90deg,#10B981,#FDE68A,#38BDF8);transform-origin:left;transform:scaleX(0);
  animation:spBar 3.1s cubic-bezier(.65,.05,.36,1) .4s forwards;box-shadow:0 0 18px rgba(110,231,183,.6)}
.splash .bar i::after{content:'';position:absolute;inset:0;background:linear-gradient(90deg,transparent,rgba(255,255,255,.7),transparent);background-size:40% 100%;background-repeat:no-repeat;animation:spShine 1.2s linear infinite}
.splash .meta{display:flex;justify-content:space-between;align-items:center;margin-top:.6rem;font-size:.74rem;color:#94A3B8;letter-spacing:.4px;animation:spUp .8s cubic-bezier(.16,1,.3,1) .55s both}
.splash .meta .pc{--p:0;counter-reset:p var(--p);font-weight:800;color:#FFFFFF;font-size:.95rem;animation:spPct 3.1s cubic-bezier(.65,.05,.36,1) .4s forwards}
.splash .meta .pc::after{content:counter(p) ' %'}
.splash .meta .msg{position:relative;height:1.2em;overflow:hidden;min-width:220px}
.splash .meta .msg span{position:absolute;left:0;top:0;white-space:nowrap;transition:none}
.splash .meta .msg .a{animation:spHide 0s linear 3.5s forwards}
.splash .meta .msg .b{opacity:0;color:#6EE7B7;font-weight:700;animation:spUp .5s ease 3.5s forwards}
@property --p{syntax:'<integer>';initial-value:0;inherits:false}
@keyframes spPct{to{--p:100}}
@keyframes spDraw{to{stroke-dashoffset:0}}
@keyframes spFill{to{fill-opacity:.93;stroke:rgba(4,10,18,.85)}}
@keyframes spFade{to{opacity:1}}
@keyframes spHide{to{opacity:0;visibility:hidden}}
@keyframes spPop{0%{opacity:0;transform:scale(0)}100%{opacity:1;transform:scale(1)}}
@keyframes spRing{0%{opacity:.9;transform:scale(1)}100%{opacity:0;transform:scale(5)}}
@keyframes spSpin{to{transform:rotate(360deg)}}
@keyframes spBar{0%{transform:scaleX(0)}35%{transform:scaleX(.42)}55%{transform:scaleX(.58)}80%{transform:scaleX(.86)}100%{transform:scaleX(1)}}
@keyframes spShine{from{background-position:-40% 0}to{background-position:140% 0}}
@keyframes spScan{0%{top:-90px;opacity:1}90%{opacity:1}100%{top:100%;opacity:0}}
@keyframes spUp{from{opacity:0;transform:translateY(14px)}to{opacity:1;transform:none}}
@keyframes spIn{from{opacity:0;transform:scale(.97)}to{opacity:1;transform:none}}
@keyframes spFlag{from{transform:scaleX(0)}to{transform:scaleX(1)}}
@keyframes spGrid{to{background-position:26px 26px}}
@keyframes spOut{0%{opacity:1;transform:none;filter:none}100%{opacity:0;transform:scale(1.06);filter:blur(10px);visibility:hidden;pointer-events:none}}
@media (max-width:900px){.splash .stage{grid-template-columns:1fr;justify-items:center;text-align:left}.splash .mapw{height:38vh}.splash .ptag{display:none}}
@media (prefers-reduced-motion:reduce){.splash,.st-key-splashwrap{display:none!important}}
</style>"""
CSS+="""<style>
/* ================= bandeau institutionnel (ministère + titre + thème) ================= */
.st-key-govbar{position:relative;background:#FFFFFF;border:1px solid #E3E9F1;border-radius:16px;padding:.7rem 1rem .8rem!important;margin-bottom:.6rem;overflow:hidden;
  box-shadow:0 1px 2px rgba(16,24,40,.04),0 10px 26px -20px rgba(15,45,80,.35)}
.st-key-govbar::after{content:'';position:absolute;left:0;right:0;bottom:0;height:4px;
  background:linear-gradient(90deg,#D21034 0 9%,#006A4E 9% 34%,#FFCE00 34% 52%,#006A4E 52% 70%,#FFCE00 70% 88%,#006A4E 88% 100%)}
.gov{display:flex;align-items:center;gap:1rem;min-width:0}
.gov img{height:62px;width:auto;flex:none}
.gov .gm{display:flex;flex-direction:column;min-width:0;max-width:330px}
.gov .gm .rt{font-family:Georgia,'Times New Roman',serif!important;font-weight:700;font-size:.82rem;letter-spacing:1.6px;text-transform:uppercase;color:#111827}
.gov .gm .rt::after{content:'';display:block;width:42px;height:3px;border-radius:2px;background:#16704F;margin:.28rem 0 .3rem}
.gov .gm b{font-size:.8rem;font-weight:600;color:#1F2937;line-height:1.3}
.gov .sep{width:1px;align-self:stretch;background:linear-gradient(180deg,transparent,#CBD5E1,transparent);margin:0 .4rem;flex:none}
.gov .gd{display:flex;flex-direction:column;min-width:0}
.gov .gd .k{font-size:.66rem;font-weight:800;letter-spacing:1.5px;text-transform:uppercase;color:#0E7490}
.gov .gd b{font-size:1.35rem;font-weight:800;color:#0F172A;line-height:1.15;margin:.1rem 0}
.gov .gd small{font-size:.76rem;color:#64748B}
.st-key-govbar [data-testid=stButtonGroup]{justify-content:flex-end}
.st-key-govbar [data-testid=stButtonGroup] button{min-height:2.2rem;padding:.25rem .8rem}
.st-key-govbar [data-testid=stButtonGroup] button p{font-size:.8rem;font-weight:700}
.st-key-govbar [data-testid=stButtonGroup] button[kind=segmented_controlActive],.st-key-govbar [data-testid=stButtonGroup] button[aria-checked=true]{background:#0F766E;border-color:#0F766E}
.st-key-govbar [data-testid=stButtonGroup] button[kind=segmented_controlActive] span,.st-key-govbar [data-testid=stButtonGroup] button[kind=segmented_controlActive] p,.st-key-govbar [data-testid=stButtonGroup] button[aria-checked=true] p{color:#FFFFFF}
@media (max-width:1100px){.gov .gm{display:none}.gov .sep{display:none}}
/* ================= accueil : illustration du domaine ================= */
.scene{position:relative;border-radius:22px;overflow:hidden;border:1px solid #E3E9F1;background:linear-gradient(180deg,#E0F2FE 0%,#F0F9FF 55%,#ECFDF5 100%);margin-top:2rem}
.scene svg{display:block;width:100%;height:auto}
.scene .wire{fill:none;stroke:#1E293B;stroke-width:1.4;stroke-dasharray:6 5;animation:wire 2.5s linear infinite}
@keyframes wire{to{stroke-dashoffset:-22}}
.scene .spark{fill:#FBBF24;animation:spark 2.6s ease-in-out infinite}
@keyframes spark{0%,100%{opacity:.25}50%{opacity:1}}
.scene .drop{fill:#0EA5E9;animation:drip 2.2s ease-in infinite}
@keyframes drip{0%{transform:translateY(0);opacity:0}15%{opacity:1}100%{transform:translateY(26px);opacity:0}}
.scene .win{fill:#FDE68A;animation:spark 3.4s ease-in-out infinite}
.scene .lab{position:absolute;display:flex;align-items:center;gap:.45rem;background:rgba(255,255,255,.92);border:1px solid #E2E8F0;border-radius:999px;padding:.3rem .75rem .3rem .35rem;
  font-size:.76rem;font-weight:700;color:#0F172A;box-shadow:0 10px 24px -14px rgba(15,45,80,.45);white-space:nowrap;animation:rise .9s cubic-bezier(.16,1,.3,1) both}
.scene .lab i{width:24px;height:24px;border-radius:50%;display:flex;align-items:center;justify-content:center;color:#FFFFFF;font-size:.7rem;background:var(--c)}
.scene .lab span{font-weight:400;color:#475569;margin-left:.15rem}
.svc{display:flex;align-items:center;gap:.8rem;background:#FFFFFF;border:1px solid #E3E9F1;border-radius:16px;padding:.85rem 1rem;height:100%;
  box-shadow:0 1px 2px rgba(16,24,40,.04);transition:transform .3s ease,box-shadow .3s ease;animation:rise .8s cubic-bezier(.16,1,.3,1) both}
.svc:hover{transform:translateY(-4px);box-shadow:0 20px 36px -24px rgba(15,45,80,.5)}
.svc .ic{width:44px;height:44px;border-radius:14px;flex:none;display:flex;align-items:center;justify-content:center;font-size:1.1rem;color:var(--c);background:var(--s)}
.svc b{display:block;font-size:1.25rem;font-weight:800;color:#0F172A;line-height:1.1}
.svc span{font-size:.75rem;color:#64748B}
.mds{display:flex;align-items:center;gap:.7rem}
.mds .ic{flex:none;width:40px;height:40px;border-radius:12px;display:flex;align-items:center;justify-content:center;font-size:1rem;color:var(--c);background:var(--s);transition:transform .4s cubic-bezier(.34,1.56,.64,1)}
[class*="st-key-mod"]:hover .mds .ic{transform:rotate(-8deg) scale(1.1)}
.mds b{font-size:.92rem;color:#0F172A;line-height:1.2}
.mds .no{display:block;font-size:.62rem;font-weight:800;color:#94A3B8;letter-spacing:1px}
.st-key-mod1 .mds b{color:#FFFFFF}.st-key-mod1 .mds .no{color:#6EE7B7}.st-key-mod1 .mds .ic{background:rgba(255,255,255,.12);color:#FDE68A}
</style>"""
CSS='\n'.join(l for l in CSS.replace('</style><style>','').splitlines() if l.strip())   # une ligne vide fermerait le bloc HTML dans st.markdown

# ---------------------------------------------------------------------------
# Thème sombre : surcharge ajoutée au CSS de base quand l'utilisateur choisit « Sombre ».
# ---------------------------------------------------------------------------
CSS_DARK = """
:root{--ink:#F1F5F9;--txt:#E2E8F0;--muted:#94A3B8;--line:#22314A;--bg:#0B1220}
.stApp,[data-testid=stMain]{background:#0B1220!important;color:#E2E8F0}
[data-testid=stHeader]{background:#0B1220!important;border-bottom-color:#1C2940!important}
[data-testid=stHeader] *,[data-testid=stToolbar] *{color:#CBD5E1!important}
.stApp [data-testid=stMarkdownContainer],.stApp [data-testid=stMarkdownContainer] p,.stApp [data-testid=stWidgetLabel] p,.stApp label p,.stApp [data-testid=stCaptionContainer]{color:#E2E8F0}
.stApp [data-testid=stCaptionContainer]{color:#94A3B8!important}
/* menu latéral */
[data-testid=stSidebar]{background:#0F1829!important;box-shadow:0 14px 28px rgba(0,0,0,.6)!important}
.brand{border-bottom-color:#22314A}.brand .bt{color:#F8FAFC}.brand .bt small{color:#94A3B8}
.sbfoot{border-top-color:#22314A;color:#94A3B8}.sbfoot b{color:#E2E8F0}
[data-testid=stSidebar] [role=radiogroup] label p{color:#E2E8F0!important}
[data-testid=stSidebar] [role=radiogroup] label:hover{background:rgba(74,222,128,.14)}
[data-testid=stSidebar] [role=radiogroup] label:has(input:checked){background:rgba(74,222,128,.22)}
[data-testid=stSidebar] [role=radiogroup] label:has(input:checked) p{color:#DCFCE7!important}
/* surfaces */
.st-key-govbar,.st-key-topbar,.st-key-titlebox,[class*="st-key-card"],.hk,.ins,[class*="st-key-mod"],.flow,.svc,.stat,.about{background:#111B2E!important;border-color:#22314A!important;box-shadow:0 18px 40px -28px rgba(0,0,0,.8)!important}
.st-key-mod1{background:linear-gradient(140deg,#03241C 0%,#064E3B 45%,#0E4C8A 100%)!important}
.gov .gm .rt,.gov .gd b,.ttl,.ctitle,.hk .n,.ins .big,.md b,.mds b,.sech h2,.svc b,.fs b,.kpi .v,.htable td:first-child,.anlist b{color:#F1F5F9!important}
.gov .gm b{color:#CBD5E1}.gov .gd small,.sub,.hk .t,.hk .tag,.ins .lead,.md p,.sech p,.svc span,.fs span,.kpi .l,.topctx,.leg,.bars,.htable td{color:#94A3B8!important}
.hk .n small,.ins .big small{color:#94A3B8}
.ctitle{border-bottom-color:#22314A}
.kpi{background:linear-gradient(135deg,#16233A,#111B2E)!important;border-color:#22314A}.kpi i{color:#5EEAD4}
.bars .tr{background:#1E293B}.bars b{color:#E2E8F0}
.ins .viz{border-top-color:#22314A}
.tags span{background:rgba(34,211,238,.1);border-color:rgba(34,211,238,.3);color:#A5F3FC}.tags span.no{background:rgba(244,63,94,.12);border-color:rgba(244,63,94,.35);color:#FECDD3}
.scene{border-color:#22314A;background:linear-gradient(180deg,#0B1A33 0%,#0E2238 55%,#0D2A2A 100%)}
.scene .lab{background:rgba(15,24,41,.92);border-color:#22314A;color:#F1F5F9}.scene .lab span{color:#94A3B8}
.scene .wire{stroke:#94A3B8}
.fs .num{box-shadow:0 0 0 6px #111B2E,0 10px 20px -8px rgba(5,150,105,.6)}
.sig{background:#111B2E;color:#E2E8F0}.warn{background:rgba(250,204,21,.08);color:#FDE68A}.tour{background:rgba(74,222,128,.12);border-color:rgba(74,222,128,.35);color:#E2E8F0}
.foot{background:#0B1220!important;border-top-color:#1C2940!important;color:#64748B!important}
.htable th{color:#94A3B8;border-bottom-color:#22314A}.htable td{border-bottom-color:#22314A}
.anlist>div{border-bottom-color:#22314A}
/* graphiques et tableaux */
[data-testid=stPlotlyChart]{background:#0F1A2C!important;border-color:#22314A!important;box-shadow:none!important}
[class*="st-key-card"] iframe{border-color:#22314A}
[data-testid=stDataFrame]{filter:invert(.9) hue-rotate(180deg);box-shadow:0 0 0 1px #CFD8E3}
/* champs, boutons, onglets, volets */
[data-baseweb=select]>div,[data-baseweb=input]>div,[data-baseweb=base-input],input,textarea{background:#0F1A2C!important;border-color:#22314A!important;color:#E2E8F0!important}
[data-baseweb=select] *{color:#E2E8F0}[data-baseweb=select] svg{fill:#94A3B8}
[data-baseweb=popover] ul,[data-baseweb=popover] [role=listbox],[data-baseweb=menu]{background:#0F1A2C!important}
[data-baseweb=popover] li{color:#E2E8F0!important}[data-baseweb=popover] li:hover{background:#16223A!important}
[data-baseweb=tag]{background:#16223A!important}
[data-testid=stPopoverBody],[role=dialog]{background:#111B2E!important;color:#E2E8F0;border-color:#22314A!important}
.stButton>button,[data-testid=stDownloadButton] button,[data-testid=stPopover] button,[data-testid=stButtonGroup] button{background:#16223A;border-color:#22314A;color:#E2E8F0}
.stButton>button p,[data-testid=stDownloadButton] button p,[data-testid=stPopover] button p,[data-testid=stButtonGroup] button p{color:#E2E8F0}
[data-testid=stTabs] [role=tablist]{border-bottom-color:#22314A}[data-testid=stTabs] [role=tab] p{color:#CBD5E1}
[data-testid=stTabs] [role=tab]:hover{background:#16223A}[data-testid=stTabs] [role=tab][aria-selected=true]{background:rgba(74,222,128,.2)}[data-testid=stTabs] [role=tab][aria-selected=true] p{color:#F1F5F9}
[data-testid=stExpander] details{background:#111B2E;border-color:#22314A}[data-testid=stExpander] summary p,[data-testid=stExpander] summary span{color:#E2E8F0}
[data-testid=stSliderTickBarMin],[data-testid=stSliderTickBarMax],[data-testid=stSliderThumbValue]{color:#94A3B8!important}
.stApp [data-rac][role=group],.stApp [data-testid=stSelectbox] [data-rac]:not([role=listbox]),.stApp [data-testid=stDateInput] [data-rac][role=group]{background:#0F1A2C!important;border-color:#22314A!important}
.stApp input::placeholder{color:#94A3B8!important;opacity:1}.stApp [data-rac] input{background:transparent!important}
[role=listbox],[data-testid=stSelectboxVirtualDropdown],[data-testid=stMultiSelectDropdown]{background:#0F1A2C!important;color:#E2E8F0!important;border-color:#22314A!important}
[role=option]{color:#E2E8F0!important}[role=option][data-focused=true],[role=option]:hover{background:#16223A!important}
[data-testid=stMultiSelectTag],[data-testid=stMultiSelect] [data-rac][role=row]{background:#16223A!important;color:#E2E8F0!important}
.cdesc{color:#94A3B8!important}
.scene .h1{fill:#14532D}.scene .h2{fill:#166534}
"""


def page_css(dark=False):
    """CSS de la page : gabarit de base, plus la surcharge sombre si demandée (un seul bloc <style>)."""
    if not dark:
        return CSS
    return CSS.replace('</style>', '\n'.join(l for l in CSS_DARK.splitlines() if l.strip()) + '\n</style>')


def is_dark():
    return st.session_state.get('theme') == 'Sombre'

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
def _axis(dark):
    grid, line, tick, title = ('#1E2A3F', '#334155', '#94A3B8', '#CBD5E1') if dark else ('#EDF1F6', '#CBD5E1', '#475569', '#334155')
    return dict(gridcolor=grid,griddash='dot',zerolinecolor=line,zerolinewidth=1,showline=True,linecolor=line,linewidth=1,
                ticks='outside',ticklen=4,tickcolor=line,tickfont=dict(color=tick),title=dict(font=dict(color=title,size=12)))
def style(fig,h=380,legend=True):
    """Gabarit commun des graphiques (clair ou sombre) : axes nets, grille discrète, barres arrondies liserées, infobulles lisibles."""
    dark=is_dark(); edge='#0F1A2C' if dark else '#FFFFFF'; ax=_axis(dark)
    fig.update_layout(height=h,paper_bgcolor='rgba(0,0,0,0)',plot_bgcolor='rgba(0,0,0,0)',font=dict(family=FONT.replace("'",''),color='#CBD5E1' if dark else '#212529',size=12),
        margin=dict(l=6,r=10,t=34,b=6),showlegend=legend,legend=dict(orientation='h',yanchor='bottom',y=1.02,x=0,xanchor='left',font=dict(size=11),title=dict(side='left'),
        bgcolor='rgba(0,0,0,0)',itemsizing='constant'),barcornerradius=5,bargap=.22,xaxis=ax,yaxis=ax,
        hoverlabel=dict(bgcolor='rgba(15,23,42,.97)' if dark else 'rgba(255,255,255,.97)',bordercolor='#334155' if dark else '#CBD5E1',
                        font=dict(color='#E2E8F0' if dark else '#1A202C',size=12,family=FONT.replace("'",''))))
    if not fig.layout.title.text: fig.update_layout(title_text='')   # sinon Plotly affiche « undefined » sur les graphiques animés
    fig.update_traces(marker_line_color=edge,marker_line_width=1,selector=dict(type='bar'))
    fig.update_traces(marker_line_color=edge,marker_line_width=1,selector=dict(type='histogram'))
    fig.update_traces(marker=dict(cornerradius=6,line=dict(color=edge,width=2)),tiling=dict(pad=2),selector=dict(type='treemap'))
    if dark:
        fig.update_polars(bgcolor='rgba(0,0,0,0)',radialaxis=dict(gridcolor='#22314A',linecolor='#334155',tickfont=dict(color='#94A3B8')),
                          angularaxis=dict(gridcolor='#22314A',linecolor='#334155'))
        fig.update_annotations(bgcolor='rgba(15,26,44,.85)')
        fig.update_coloraxes(colorbar=dict(tickfont=dict(color='#CBD5E1'),title=dict(font=dict(color='#CBD5E1'))))
    for tr in fig.data:
        if tr.type=='scatter' and tr.mode and 'markers' in tr.mode and not (tr.marker and tr.marker.symbol=='x'):
            tr.update(marker_line=dict(color=edge,width=1.4))
            if 'lines' in tr.mode and not tr.marker.size: tr.update(marker_size=7)
        if tr.type=='scatter' and tr.mode and 'lines' in tr.mode and not (tr.line and tr.line.width): tr.update(line_width=2.6)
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


# ---------------------------------------------------------------------------
# Écran de premier chargement : la carte du Togo se dessine préfecture par préfecture,
# puis « s'allume » selon le taux d'accès à l'électricité ; les agences apparaissent ensuite.
# HTML + CSS uniquement (st.markdown n'exécute pas de JavaScript).
# ---------------------------------------------------------------------------
_LON0, _LAT1, _K = -0.16, 11.16, 100.0          # projection équirectangulaire simple (le Togo est étroit : cos(lat) ≈ 0,99)
_LIGHT = [(0, (43, 58, 103)), (20, (126, 58, 54)), (45, (194, 84, 26)), (70, (245, 158, 11)), (100, (253, 230, 138))]


def _xy(lon, lat):
    return (lon - _LON0) * _K, (_LAT1 - lat) * _K


def _rdp(pts, eps):
    """Simplification de Douglas-Peucker (itérative) pour alléger les contours."""
    pts = np.asarray(pts, dtype=float)
    if len(pts) < 4:
        return pts
    keep = np.zeros(len(pts), bool); keep[0] = keep[-1] = True
    stack = [(0, len(pts) - 1)]
    while stack:
        a, b = stack.pop()
        if b <= a + 1:
            continue
        seg = pts[b] - pts[a]; n = np.hypot(*seg)
        rel = pts[a + 1:b] - pts[a]
        d = np.abs(seg[0] * rel[:, 1] - seg[1] * rel[:, 0]) / n if n else np.hypot(rel[:, 0], rel[:, 1])
        i = int(np.argmax(d))
        if d[i] > eps:
            m = a + 1 + i; keep[m] = True; stack += [(a, m), (m, b)]
    return pts[keep]


def _light(v):
    if v is None or not np.isfinite(v):
        return '#334155'
    v = min(max(float(v), 0), 100)
    for (a, ca), (b, cb) in zip(_LIGHT, _LIGHT[1:]):
        if v <= b:
            t = (v - a) / (b - a)
            return '#%02X%02X%02X' % tuple(round(x + (y - x) * t) for x, y in zip(ca, cb))
    return '#FDE68A'


@st.cache_data(show_spinner=False)
def _splash_svg(_geo, elec, agencies):
    """SVG du Togo (39 préfectures + agences). `elec` : tuple (code, taux) ; `agencies` : tuple (lon, lat, opérateur)."""
    rate = dict(elec); items = []
    for f in _geo['features']:
        code = f['properties']['prefecture']; g = f['geometry']
        polys = g['coordinates'] if g['type'] == 'MultiPolygon' else [g['coordinates']]
        d = ''
        for poly in polys:
            ring = _rdp([_xy(*pt[:2]) for pt in poly[0]], .55)
            if len(ring) >= 3:
                d += 'M' + 'L'.join(f'{x:.1f} {y:.1f}' for x, y in ring) + 'Z'
        cy = np.mean([pt[1] for poly in polys for pt in poly[0]])
        items.append((-cy, code, d))                   # du littoral vers les Savanes
    items.sort()
    paths = ''.join(f"<path d='{d}' pathLength='1' style='--i:{i};--c:{_light(rate.get(code))}'/>" for i, (_, code, d) in enumerate(items))
    dots = ''.join(f"<circle class='{'t' if op == 'TdE' else 'e'}' cx='{x:.1f}' cy='{y:.1f}' r='2.3' style='--j:{j}'/>"
                   for j, (x, y, op) in enumerate(sorted((*_xy(lo, la), op) for lo, la, op in agencies)))
    lx, ly = _xy(1.2225, 6.1319)                       # Lomé
    return (f"<svg class='tg' viewBox='-4 -4 205 513' preserveAspectRatio='xMidYMid meet' aria-hidden='true'>"
            f"<g>{paths}</g><g class='lit'>{dots}</g><circle class='halo' cx='{lx:.1f}' cy='{ly:.1f}' r='3' style='--j:0;opacity:0'/></svg>")


def splash(P, A, geo, logo_b64, nat_elec):
    """Écran d'ouverture (une seule fois par session). Disparaît à la fin du premier rendu : voir splash_done()."""
    ags = A[A.statut.isin(['En service', 'Non renseigné'])].dropna(subset=['lat', 'lon'])
    svg = _splash_svg(geo, tuple(zip(P.prefecture, P.elec_2021.astype(float))), tuple(zip(ags.lon.round(4), ags.lat.round(4), ags.operateur)))
    steps = [('fa-people-group', 'Recensements 2010 et 2022', f"{pfmt(P.pop2022.sum())} habitants · 39 préfectures"),
             ('fa-bolt', 'Accès à l’électricité 2018–2021', f"de {pfmt(nat_elec['2018'], 1)} % à {pfmt(nat_elec['2021'], 1)} % au niveau national"),
             ('fa-location-dot', 'Agences CEET et TdE', f"{len(ags)} guichets géolocalisés"),
             ('fa-bullseye', 'Indice de besoin', '5 000 pondérations testées')]
    li = ''.join(f"<li style='--d:{.55 + k * .62:.2f}s'><span class='stt'><span class='sp'></span><span class='ok'><i class='fas fa-check'></i></span></span>"
                 f"<span>{t}<small>{s}</small></span></li>" for k, (_, t, s) in enumerate(steps))
    return f"""<div class='splash' role='status' aria-label='Chargement du tableau de bord'>
  <div class='orb o1'></div><div class='orb o2'></div><div class='orb o3'></div>
  <div class='flag'><i></i><i></i><i></i><i></i><i></i></div>
  <div class='stage'>
    <div class='mapw'>{svg}<div class='scan'></div>
      <div class='ptag' style='left:104%;top:3%;animation-delay:1.9s'><b>Savanes</b></div>
      <div class='ptag' style='left:100%;top:47%;animation-delay:1.6s'><b>Centrale</b></div>
      <div class='ptag' style='left:100%;top:95.5%;animation-delay:1.3s'><b>Lomé</b> · littoral</div></div>
    <div class='txt'>
      <div class='brandl'><img src='data:image/png;base64,{logo_b64}' alt=''/><div><div class='o'>Togo <em>AI Lab</em></div><div class='s'>Data Challenge · Administration territoriale</div></div></div>
      <h1>Accès aux services publics, <em>en relief</em></h1>
      <div class='ld'>Le pays s’allume à mesure que l’électricité progresse : plus une préfecture est claire, plus ses ménages sont raccordés.</div>
      <ul class='spsteps'>{li}</ul>
      <div class='bar'><i></i></div>
      <div class='meta'><span class='msg'><span class='a'>Préparation du tableau de bord…</span><span class='b'>Tableau de bord prêt</span></span><span class='pc'></span></div>
    </div>
  </div>
</div>"""


def splash_done(elapsed):
    """À la fin du premier rendu : l'écran s'efface après une durée minimale (le délai part de son apparition)."""
    st.markdown(f"<style>.splash{{animation-delay:{max(3.9, elapsed + .5):.2f}s!important}}</style>", unsafe_allow_html=True)
