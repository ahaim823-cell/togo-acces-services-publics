import base64
import json
import time
from pathlib import Path

import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from lib import (
    AN, BL, CY, GO, GR, RD, VI, CSS, THEME, THEME_SCALES, REGCOL, REGNAME, PASTEL, TEAL,
    anim, basemap, cdesc, csv_btn, ctitle, footer, is_dark, kpi, load, page_css, pfmt, rname, signal, splash, splash_done, style, title_box, warn,
    apply_agency_filters, allocate_national_total_by_population, weighted_gini, weighted_lorenz,
    calculate_need_index, need_score_components,
)

ROOT = Path(__file__).resolve().parent
ASSET_DIR = ROOT / 'assets'
REPO_URL = 'https://github.com/ahaim823-cell/togo-acces-services-publics'

st.set_page_config(page_title='Togo · Accès aux services publics', page_icon=str(ASSET_DIR / 'logo.png'),
                   layout='wide', initial_sidebar_state='auto')   # menu replié d'office sur téléphone
# thème clair / sombre : le sélecteur (bandeau du haut) garde toujours une valeur
if st.session_state.get('theme') not in ('Clair', 'Sombre'):
    st.session_state.theme = st.session_state.get('_theme_last', 'Clair')
st.session_state._theme_last = st.session_state.theme
st.markdown(page_css(is_dark()), unsafe_allow_html=True)

D = load()
P, A, C, K, R, U, E, I = D['P'], D['A'], D['C'], D['K'], D['R'], D['U'], D['E'], D['I']
GEO = D['GEO']
with open(AN / 'national.json', encoding='utf-8') as fh:
    NAT = json.load(fh)
LOGO = base64.b64encode((ASSET_DIR / 'logo_lion.png').read_bytes()).decode()
MIN_LOGO = base64.b64encode((ASSET_DIR / 'logo_ministere_embleme.png').read_bytes()).decode()
MINISTERE = 'Ministère de l’Efficacité du service public et de la Transformation numérique'

# écran d'ouverture : uniquement au premier chargement de la session
FIRST_RUN = not st.session_state.get('_splash_seen')
st.session_state._splash_seen = True
with st.container(key='splashwrap'):
    if FIRST_RUN:
        _T0 = time.perf_counter()
        st.markdown(splash(P, A, GEO, LOGO, NAT['elec']), unsafe_allow_html=True)

# ------------------------------------------------------------------ navigation (menu latéral du portail)
PAGES = ['Accueil', 'Vue 3D du territoire', 'Profil des territoires', 'Évolution 2010–2022', 'Accès à l’électricité',
         'Agences CEET / TdE', 'État civil et identité', 'Priorités et simulateur', 'Fiche territoire', 'Méthode et qualité']
ICONS = ['home', 'view_in_ar', 'groups', 'timeline', 'bolt', 'water_drop', 'badge', 'target', 'location_on', 'fact_check']
TOUR = [(1, "Le constat : 8,1 millions d’habitants, des écarts d’accès extrêmes d’une préfecture à l’autre. Faites pivoter la carte 3D."),
        (2, "Les territoires n’ont pas le même poids : une commune peut être 35 fois plus peuplée qu’une autre."),
        (3, "Le découpage a changé depuis 2010 : nous comparons des unités équivalentes pour ne pas fausser la croissance."),
        (4, "Électricité : 57,8 % d’accès en 2021, mais 18 préfectures restent sous 25 %."),
        (5, "Agences CEET et TdE : 1,1 guichet pour 100 000 habitants, et 5 préfectures sans aucune agence."),
        (6, "État civil et identité : des séries nationales, avec les valeurs aberrantes signalées."),
        (7, "Où agir en premier ? Réglez les poids et simulez le nombre d’agences à créer."),
        (8, "Chaque préfecture a sa fiche, avec son rang et son profil.")]


def go_page(i): st.session_state.nav = PAGES[i]
def start_tour(): st.session_state.tour = 0; go_page(TOUR[0][0])
def step(d):
    t = st.session_state.tour + d
    if 0 <= t < len(TOUR): st.session_state.tour = t; go_page(TOUR[t][0])
def stop_tour(): st.session_state.tour = None
DEFAULTS = dict(f_reg=[], f_pref=[], f_op=['TdE', 'CEET'], f_st=['En service', 'Non renseigné'], f_years=(2014, 2022),
                f_elec_year=2021, f_communes=[], f_cantons=[])
def reset():
    for k, v in DEFAULTS.items(): st.session_state[k] = v
for k, v in (DEFAULTS | dict(tour=None, nav=PAGES[0])).items(): st.session_state.setdefault(k, v)

with st.sidebar:
    st.markdown(f"""<div class='brand'><img src='data:image/png;base64,{LOGO}' alt='Togo AI Lab'/>
      <div class='bt'>Accès aux<br>services publics<small>Togo AI Lab · Défi 2</small></div></div>""", unsafe_allow_html=True)
    nav = st.radio('Navigation', PAGES, key='nav', format_func=lambda p: f":material/{ICONS[PAGES.index(p)]}: {p}")
    st.markdown("<div class='sbfoot'><b>Sources</b> · RGPH 2010 et 2022, électricité 2018–2021, agences CEET et TdE (déc. 2024), "
                "état civil, documents d’identité.<br>© République Togolaise · données ouvertes</div>", unsafe_allow_html=True)

# ------------------------------------------------------------------ bandeau institutionnel : ministère, titre, thème
with st.container(key='govbar'):
    g1, g2 = st.columns([8, 2.2], vertical_alignment='center')
    g1.markdown(f"""<div class='gov'><img src='data:image/png;base64,{MIN_LOGO}' alt='Armoiries de la République Togolaise'/>
      <div class='gm'><span class='rt'>République Togolaise</span><b>{MINISTERE}</b></div><span class='sep'></span>
      <div class='gd'><span class='k'>Tableau de bord</span><b>Accès aux services publics</b><small>Administration territoriale · Data Challenge Togo AI Lab</small></div></div>""",
                unsafe_allow_html=True)
    g2.segmented_control('Thème', ['Clair', 'Sombre'], key='theme', label_visibility='collapsed', width='stretch',
                         format_func=lambda t: (':material/light_mode: ' if t == 'Clair' else ':material/dark_mode: ') + t)

# changement de page : retour en haut, et sur téléphone le menu se referme pour laisser voir la page choisie
if st.session_state.get('_last_nav', nav) != nav:
    st.session_state._navn = st.session_state.get('_navn', 0) + 1   # contenu unique : sinon le cadre est réutilisé sans relancer le script
    with st.container(key='navfx'):
        st.iframe(f"""<!-- {st.session_state._navn} --><script>
          const P = window.parent, d = P.document;
          for (const el of [d.querySelector('[data-testid=stMain]'), d.querySelector('[data-testid=stAppViewContainer]'), d.scrollingElement])
            if (el) el.scrollTo({{top: 0, behavior: 'instant'}});
          const sb = d.querySelector('[data-testid=stSidebar]');
          if (P.innerWidth < 640 && sb && sb.getBoundingClientRect().right > 40) {{ const b = d.querySelector('[data-testid=stSidebarCollapseButton] button'); if (b) b.click(); }}
        </script>""", height=1)
st.session_state._last_nav = nav

# ------------------------------------------------------------------ barre d'en-tête (sélecteur + panneau « Filtres »)
with st.container(key='topbar'):
    hc1, hc2, hc3 = st.columns([3, 4.8, 1.4], vertical_alignment='center')
    regs = hc1.multiselect('Régions', [rname(r) for r in REGNAME], key='f_reg', placeholder='Toutes les régions')
    ctx = hc2.empty()
    with hc3.popover('Filtres', icon=':material/tune:', width='stretch'):
        st.markdown('**Filtres généraux**')
        popts = sorted(P[P.reg.isin(regs)].nom if regs else P.nom)
        st.session_state.f_pref = [x for x in st.session_state.f_pref if x in popts]
        prefs = st.multiselect('Préfectures', popts, key='f_pref', placeholder='Toutes les préfectures')
        ops = st.multiselect('Opérateur des agences', ['TdE', 'CEET'], key='f_op', placeholder='Choisir un opérateur')
        sts = st.multiselect('Statut des agences', ['En service', 'Non renseigné', 'En construction', 'Inachevé'], key='f_st', placeholder='Choisir un statut')
        elec_year = st.selectbox('Année de référence (électricité)', [2018, 2019, 2020, 2021], key='f_elec_year')
        yrs = st.slider('Période (état civil, identité)', 2014, 2022, key='f_years')
        st.button('Réinitialiser les filtres', on_click=reset, width='stretch', icon=':material/restart_alt:')

@st.cache_data(show_spinner=False, max_entries=64)
def perimeter(regs, prefs, ops, sts):
    """Préfectures et agences du périmètre filtré (mis en cache : le calcul n'est refait que si un filtre change)."""
    mask = pd.Series(True, index=P.index)
    if regs: mask &= P.reg.isin(regs)
    if prefs: mask &= P.nom.isin(prefs)
    pf = P[mask].copy()
    af = A[A.operateur.isin(ops) & A.statut.isin(sts) & A.nom_pref.isin(pf.nom)].copy()
    return apply_agency_filters(pf, af, C, list(ops)), af


Pf, Af = perimeter(tuple(regs), tuple(prefs), tuple(ops), tuple(sts))
Pf, Af = Pf.copy(), Af.copy()
P_ALL = perimeter((), (), ('TdE', 'CEET'), ('En service', 'Non renseigné'))[0]   # référence nationale (accueil)
elec_col = f'elec_{elec_year}'
Pf['sans_elec_reference'] = Pf.pop2022 * (1 - Pf[elec_col] / 100)
Cf = C[C.prefecture.isin(Pf.prefecture)]
Kf = K[K.prefecture.isin(Pf.prefecture)].copy()
if Pf.empty: st.warning('Aucune préfecture ne correspond aux filtres.'); st.stop()
pop = Pf.pop2022.sum()
sel = f"{len(Pf)} préfecture(s) sélectionnée(s)" if len(Pf) < 39 else 'Ensemble du pays'
ctx.markdown(f"<div class='topctx'><b>{sel}</b> · opérateurs : {', '.join(ops) or 'aucun'} · électricité {elec_year} · "
             f"population 2010 et 2022 · état civil et identité {yrs[0]}–{yrs[1]}</div>", unsafe_allow_html=True)
if st.session_state.tour is not None:
    t = st.session_state.tour
    st.markdown(f"<div class='tour'><b>Parcours guidé · étape {t + 1}/{len(TOUR)}</b> — {TOUR[t][1]}</div>", unsafe_allow_html=True)
    b = st.columns([1, 1, 1, 6]); b[0].button('← Précédent', on_click=step, args=(-1,), disabled=t == 0)
    b[1].button('Suivant →', on_click=step, args=(1,), disabled=t == len(TOUR) - 1); b[2].button('Quitter', on_click=stop_tour)
CM = {rname(k): v for k, v in REGCOL.items()}
SUB = 'Défi « Administration territoriale » · Data Challenge Togo AI Lab'

# ------------------------------------------------------------------ composants partagés
SCALE_STOPS = {
    'Blues': ['#DCEAF7', '#9CC3E4', '#4A8FC8', '#173F7A'],
    'YlOrBr': ['#FFF3B8', '#FDC34C', '#E07A12', '#8A3A06'],
    'PuBu': ['#ECE7F2', '#A6BDDB', '#3690C0', '#034E7B'],
    'OrRd': ['#FDE6CC', '#FC9F6E', '#E0452F', '#8E0B0B'],
    'Teal': ['#D3EEEA', '#7CC7BF', '#2A9289', '#0B5550'],
    'Purples': ['#E7E1F2', '#B3A4D8', '#7C64B8', '#43307F'],
}


# cartes : la molette fait défiler la page (zoom par les boutons + / −), sinon la carte « avale » le défilement
MAPCFG = {'scrollZoom': False}
@st.cache_resource(show_spinner=False)
def _fig_store():
    from collections import OrderedDict
    return OrderedDict()


def _dep_names(code, out):
    """Noms globaux et variables libres lus par une fonction (et ses lambdas internes)."""
    out.update(code.co_names); out.update(code.co_freevars)
    for c in code.co_consts:
        if hasattr(c, 'co_code'): _dep_names(c, out)
    return out


def _code_sig(code):
    """Signature stable du code (les objets code internes ont une adresse qui change à chaque exécution)."""
    return (code.co_code, tuple(_code_sig(c) if hasattr(c, 'co_code') else repr(c) for c in code.co_consts))


def _fingerprint(v):
    if isinstance(v, (pd.DataFrame, pd.Series)):
        try: h = pd.util.hash_pandas_object(v, index=True).to_numpy().tobytes()
        except TypeError: h = v.to_json().encode()
        cols = tuple(map(str, v.columns)) if isinstance(v, pd.DataFrame) else (str(v.name),)
        return ('df', cols, v.shape, hash(h))
    if isinstance(v, np.ndarray): return ('np', v.shape, hash(v.tobytes()))
    if isinstance(v, (str, int, float, bool, type(None), tuple, list, set, dict, range)):
        r = repr(v)
        return ('v', r if len(r) < 4000 else id(v))      # grosses constantes (contours, etc.) : identité
    return ('o', type(v).__name__)                       # modules, fonctions : ne changent pas pendant l'exécution


def cfig(build):
    """Construit un graphique Plotly une seule fois par jeu de données et de réglages, puis le réutilise.
    La clé est calculée automatiquement à partir de tout ce que lit `build` (données filtrées, année, poids…) :
    un filtre qui change reconstruit le graphique, une simple revisite le reprend instantanément."""
    code = build.__code__
    env = dict(build.__globals__)
    if build.__closure__: env |= dict(zip(code.co_freevars, (c.cell_contents for c in build.__closure__)))
    deps = tuple((n, _fingerprint(env[n])) for n in sorted(_dep_names(code, set())) if n in env)
    key = (code.co_filename, code.co_firstlineno, _code_sig(code), deps, is_dark())   # un graphique par thème (clair / sombre)
    store = _fig_store()
    if key in store:
        store.move_to_end(key); return store[key]
    fig = build()
    store[key] = fig
    while len(store) > 300: store.popitem(last=False)
    return fig


def details(title, sections):
    """Fenêtre « Détails » du portail : contexte, méthode, sources, limites."""
    @st.dialog(title, width='large')
    def _show():
        for head, body in sections:
            st.markdown(f"<h5 style='color:{TEAL};font-weight:700;margin:.4rem 0 .3rem'>{head}</h5>", unsafe_allow_html=True)
            st.markdown(body)
    return _show


def grid():
    """Grille du portail : [KPI + tableau | graphiques] sur 8 colonnes, carte sur 4 colonnes."""
    left, right = st.columns([8, 4], gap='small')
    k, c = left.columns([3, 5], gap='small')
    return k, c, right


def region_values(d, col, kind):
    g = d.groupby('region')
    if kind == 'sum':
        return g[col].sum()
    if isinstance(kind, tuple):  # ('ratio', numérateur, dénominateur, multiplicateur)
        _, num, den, mult = kind
        return g[num].sum() / g[den].sum() * mult
    return g.apply(lambda x: np.average(x[col], weights=x.pop2022), include_groups=False)


def choro(data, col, label, scale, key, hover, kind='wmean', height=560, levels=('Préfecture', 'Région')):
    """Carte choroplèthe avec les contrôles du portail : fond (satellite / plan) et niveau (préfecture / région)."""
    a, b = st.columns(2)
    fond = a.radio('Fond', ['Satellite', 'Plan'], horizontal=True, key=key + '_fond')
    niveau = b.radio('Niveau', list(levels), horizontal=True, key=key + '_niv') if len(levels) > 1 else levels[0]
    d = data.dropna(subset=[col]).copy()
    if d.empty:
        st.info('Aucune valeur disponible pour cet indicateur dans le périmètre sélectionné.'); return
    hover_name = 'nom'
    if niveau == 'Région':
        d[col] = d.region.map(region_values(d, col, kind)); hover_name = 'reg'; hover = {'reg': False}
    def _fig():
        # quelques très grandes valeurs (Golfe, Agoè-Nyivé) écrasent l'échelle : on borne les couleurs au 90e centile
        lo, hi, top = d[col].min(), d[col].quantile(.9), d[col].max()
        rng = [lo, hi] if top - lo > 2.5 * (hi - lo) else None
        fig = px.choropleth_map(d, geojson=GEO, locations='prefecture', featureidkey='properties.prefecture', color=col,
                                hover_name=hover_name, hover_data=hover, color_continuous_scale=SCALE_STOPS[scale],
                                range_color=rng, labels={col: label}, center={'lat': 8.62, 'lon': 0.98}, zoom=MAP_ZOOM)
        fig.update_traces(marker_line_color='#FFFFFF', marker_line_width=.9, marker_opacity=.8 if fond == 'Satellite' else .9)
        basemap(style(fig, height, False), fond)
        fig.update_layout(margin=dict(l=0, r=0, t=0, b=0),
                          coloraxis_colorbar=dict(orientation='h', exponentformat='none', separatethousands=True, y=.01, yanchor='bottom', x=.01, xanchor='left', len=.5, thickness=10, nticks=4,
                                                  title=dict(text=label, side='top', font=dict(size=11)),
                                                  bgcolor='rgba(15,26,44,.85)' if is_dark() else 'rgba(255,255,255,.85)', tickfont=dict(size=10)))
        return fig
    st.plotly_chart(cfig(_fig), width='stretch', key=key + '_map', config=MAPCFG)


EC_COURT = {  # libellés courts des indicateurs d'état civil (les libellés officiels complets restent au survol et dans les exports)
    "Nombre d'actes de naissances enregistrés dans les délais de 45 jours non retirés": 'Actes de naissance (45 j) non retirés',
    "Nombre d'enfants enregistrés dans les délais de 45 jours": 'Enfants enregistrés sous 45 jours',
    "Nombre d'enfants mort nés enregistrés dans les formations sanitaires": 'Mort-nés (formations sanitaires)',
    "Nombre d'enfants mort nés enregistrés hors des formations sanitaires agréées": 'Mort-nés (hors formations)',
    "Nombre d'enfants scolarisés ne disposant pas d'acte de naissance": 'Élèves sans acte de naissance',
    'Nombre de jugements supplétifs': 'Jugements supplétifs',
    "Nombre de jugements supplétifs transcrits à l'état civil": 'Jugements supplétifs transcrits',
    'Nombre de naissances enregistrées': 'Naissances enregistrées',
    'Nombre de naissances enregistrées dans les formation sanitaires': 'Naissances en formation sanitaire',
    'Nombre de naissances vivantes enregistrées dans les formations sanitaires': 'Naissances vivantes (formations)',
    'Nombre de naissances vivantes enregistrées hors des formations sanitaires agréées': 'Naissances vivantes (hors formations)'}


def ec_court(x):
    return EC_COURT.get(x, x if len(x) <= 45 else x[:44] + '…')


def htable(df):
    """Tableau HTML qui renvoie le texte à la ligne (les tableaux interactifs coupent les longs libellés)."""
    import html
    head = ''.join(f'<th>{html.escape(str(c))}</th>' for c in df.columns)
    rows = ''.join('<tr>' + ''.join(f'<td>{html.escape(str(v))}</td>' for v in r) + '</tr>' for r in df.itertuples(index=False))
    st.markdown(f"<table class='htable'><thead><tr>{head}</tr></thead><tbody>{rows}</tbody></table>", unsafe_allow_html=True)


MAP_ZOOM = 5.55   # cadrage des cartes 2D : tout le Togo, de la côte à Dapaong, tient dans la carte

_FEAT = {f['properties']['prefecture']: f['geometry'] for f in GEO['features']}
_DECK = (ASSET_DIR / 'deck3d.html').read_text(encoding='utf-8')


def _num(v, nd=2):
    return None if v is None or pd.isna(v) else round(float(v), nd)


def _rings(geom):
    polys = geom['coordinates'] if geom['type'] == 'MultiPolygon' else [geom['coordinates']]
    return [[[[round(pt[0], 4), round(pt[1], 4)] for pt in ring] for ring in poly] for poly in polys]


def deck3d(data, agencies, height=600, mode='full', year=2021):
    """Carte 3D animée (deck.gl) : blocs extrudés par préfecture, animation 2018→2021, agences pulsantes, rotation automatique."""
    weights = (st.session_state.get('w_e', 40), st.session_state.get('w_a', 30), st.session_state.get('w_c', 30))
    d = data.copy(); d['besoin'] = calculate_need_index(d, f'elec_{year}', weights)
    prefs = [{'n': r.nom, 'r': r.reg, 'pop': int(r.pop2022), 'ag': int(r.ag_total), 'a100': _num(r.ag_pour_100k) or 0.0,
              'b': _num(r.besoin, 1), 'e': [_num(getattr(r, f'elec_{y}')) for y in range(2018, 2022)], 'poly': _rings(_FEAT[r.prefecture])}
             for r in d.itertuples() if r.prefecture in _FEAT]
    ags = [{'lon': round(float(a.lon), 5), 'lat': round(float(a.lat), 5), 'op': a.operateur, 'nom': str(a.etab_nom),
            'pref': str(a.nom_pref), 'st': str(a.statut)} for a in agencies.dropna(subset=['lat', 'lon']).itertuples()]
    payload = {'mode': mode, 'year': int(year), 'prefs': prefs, 'ags': ags, 'nat': {int(k): float(v) for k, v in NAT['elec'].items()},
               'zoomHero': 5.8}
    pts = np.array([pt for pr in prefs for poly in pr['poly'] for pt in poly[0]]) if prefs else np.array([[0.98, 8.55]])
    span = max(np.ptp(pts[:, 0]) * 1.6, np.ptp(pts[:, 1]), .05)
    payload |= {'zoom': float(np.clip(6.15 - np.log2(span / 5.0), 5.9, 10)), 'center': [float(pts[:, 0].mean()), float(pts[:, 1].mean())]}
    st.iframe(_DECK.replace('__DATA__', json.dumps(payload, ensure_ascii=False).replace('</', '<\\/')), height=height)


def need_frame(data, we, wa, wc):
    d = data.copy()
    d[['score_elec', 'score_agences', 'score_couverture']] = need_score_components(d, elec_col)
    s = we + wa + wc or 1
    d['besoin'] = 100 - (d.score_elec * we + d.score_agences * wa + d.score_couverture * wc) / s
    robust_weights = np.random.default_rng(42).dirichlet([1, 1, 1], 5000)
    robust_need = 100 - d[['score_elec', 'score_agences', 'score_couverture']].to_numpy() @ robust_weights.T
    robust_rank = np.argsort(np.argsort(-robust_need, axis=0), axis=0)
    d['premier_pct'] = (robust_rank == 0).mean(axis=1) * 100
    d['top5_pct'] = (robust_rank < min(5, len(d))).mean(axis=1) * 100
    return d.sort_values('besoin', ascending=False)


SOURCES_MD = ("- Recensements général de la population 2010 et 2022 (INSEED)\n- Accès des ménages à l’électricité par préfecture, 2018–2021\n"
              "- Agences CEET (23/12/2024) et Togolaise des Eaux (19/12/2024), géolocalisées\n- État civil 2014–2019 et documents d’identité 2014–2022 (séries nationales)\n"
              "- Contours préfectoraux OCHA/HDX COD-AB 2020 (CC BY-IGO) · fond satellite Esri World Imagery")

# ================================================================== 00 · ACCUEIL
if nav == PAGES[0]:
    A_ret = A[A.statut.isin(['En service', 'Non renseigné'])]
    e18, e21 = NAT['elec']['2018'], NAT['elec']['2021']
    n_ag = int(P_ALL.ag_total.sum()); ag100 = n_ag / P.pop2022.sum() * 1e5
    sans_ag = P_ALL[P_ALL.ag_total == 0].sort_values('pop2022', ascending=False)
    low25 = int((P.elec_2021 < 25).sum())
    known21 = P.dropna(subset=['elec_2021'])
    ecart = known21.elec_2021.max() / known21.elec_2021.min()

    # ---- 1. bandeau : une phrase, deux actions, la carte 3D
    with st.container(key='herobox'):
        hl, hr = st.columns([1.02, 1], vertical_alignment='center', gap='medium')
        with hl:
            st.markdown("""<div class='htxt'><span class='eyebrow'><span class='dot'></span>Lauréat · Data Challenge Togo AI Lab</span>
              <h1>Accès aux services publics, <em>en relief</em></h1>
              <div class='lead'>Eau, électricité, état civil : où les Togolais sont-ils bien servis, et où agir en premier ?</div></div>""", unsafe_allow_html=True)
            b1, b2, _ = st.columns([1.2, 1.2, .25])
            with b1.container(key='cta1'):
                st.button('Explorer la carte 3D', on_click=go_page, args=(1,), width='stretch', icon=':material/view_in_ar:')
            with b2.container(key='cta2'):
                st.button('Parcours guidé', on_click=start_tour, width='stretch', icon=':material/play_circle:')
        with hr:
            deck3d(P, A_ret, height=430, mode='hero')

    # ---- 2. chiffres clés, à cheval sur le bandeau
    ev = [NAT['elec'][str(y)] for y in range(2018, 2022)]
    lo_v, hi_v = min(ev), max(ev)
    spark = ' '.join(f"{i * 26:.0f},{30 - (v - lo_v) / (hi_v - lo_v or 1) * 26:.1f}" for i, v in enumerate(ev))
    spark_svg = (f"<svg width='82' height='34' viewBox='-3 -3 84 38'><polyline points='{spark}' fill='none' stroke='{GO}' stroke-width='2.5' "
                 f"stroke-linecap='round' stroke-linejoin='round'/><circle cx='78' cy='{30 - (ev[-1] - lo_v) / (hi_v - lo_v or 1) * 26:.1f}' r='3.5' fill='{GO}'/></svg>")
    cards = [(BL, 'fa-people-group', 'Population', pfmt(P.pop2022.sum() / 1e6, 2), 'M', 'habitants en 2022',
              f"<span class='delta' style='background:#DBEAFE;color:#1E3A8A'>+{pfmt((U.pop2022.sum() / U.pop2010.sum() - 1) * 100, 1)} % depuis 2010</span>", ''),
             (GO, 'fa-bolt', 'Électricité', pfmt(e21, 1), '%', 'des ménages raccordés',
              f"<span class='delta' style='background:#FEF3C7;color:#92400E'>+{pfmt(e21 - e18, 1)} pts depuis 2018</span>", spark_svg),
             (CY, 'fa-building-columns', 'Guichets', str(n_ag), '', f"agences CEET et TdE",
              f"<span class='delta' style='background:#CFFAFE;color:#155E75'>{pfmt(ag100, 2)} pour 100 000 hab.</span>", ''),
             (RD, 'fa-triangle-exclamation', 'Retard', str(low25), '/ 39', 'préfectures sous 25 %',
              f"<span class='delta' style='background:#FFE4E6;color:#9F1239'>écart × {pfmt(ecart, 0)}</span>", '')]
    with st.container(key='homekpi'):
        for i, (col, (c, ic, tag, n, unit, t, delta, extra)) in enumerate(zip(st.columns(4, gap='small'), cards)):
            col.markdown(f"<div class='hk' style='--c:{c};animation-delay:{.1 * i:.1f}s'><div class='top'><span class='tag'>{tag}</span>"
                         f"<span class='ic' style='background:{c}'><i class='fas {ic}'></i></span></div>"
                         f"<div class='n'>{anim(n)}<small>{unit}</small></div><div class='t'>{t}</div>{delta}{extra}</div>", unsafe_allow_html=True)

    # ---- 3. le domaine d'étude, en image : réseau électrique, château d'eau, mairie, village
    def pylon(x, y):
        t = y - 118
        return (f"<g stroke='#334155' stroke-width='2' stroke-linecap='round'><line x1='{x - 15}' y1='{y}' x2='{x}' y2='{t}'/><line x1='{x + 15}' y1='{y}' x2='{x}' y2='{t}'/>"
                f"<line x1='{x - 27}' y1='{t + 20}' x2='{x + 27}' y2='{t + 20}'/><line x1='{x - 20}' y1='{t + 42}' x2='{x + 20}' y2='{t + 42}'/>"
                f"<line x1='{x - 11}' y1='{t + 60}' x2='{x + 7}' y2='{t + 88}'/><line x1='{x + 11}' y1='{t + 60}' x2='{x - 7}' y2='{t + 88}'/></g>"
                f"<circle class='spark' cx='{x - 27}' cy='{t + 20}' r='3.2'/><circle class='spark' cx='{x + 27}' cy='{t + 20}' r='3.2' style='animation-delay:.6s'/>")

    def house(x, y, w=34, roof='#EA580C', d=0):
        return (f"<rect x='{x}' y='{y - 26}' width='{w}' height='26' rx='2' fill='#FEF3C7' stroke='#D6B58A'/>"
                f"<polygon points='{x - 4},{y - 26} {x + w / 2},{y - 44} {x + w + 4},{y - 26}' fill='{roof}'/>"
                f"<rect class='win' x='{x + 6}' y='{y - 19}' width='8' height='8' rx='1' style='animation-delay:{d}s'/>"
                f"<rect x='{x + w - 13}' y='{y - 15}' width='8' height='15' rx='1' fill='#92400E'/>")

    def tree(x, y, r=13):
        return f"<rect x='{x - 2}' y='{y - 14}' width='4' height='14' fill='#7C4A1E'/><circle cx='{x}' cy='{y - 22}' r='{r}' fill='#15803D'/><circle cx='{x + 6}' cy='{y - 27}' r='{r * .6}' fill='#22C55E'/>"

    P1, P2, P3 = (90, 204), (270, 197), (450, 192)
    wires = ''.join(f"<path class='wire' d='M{a[0] + dx} {a[1] - 98} Q{(a[0] + b[0]) / 2 + dx} {(a[1] + b[1]) / 2 - 76} {b[0] + dx} {b[1] - 98}'/>"
                    for a, b in ((P1, P2), (P2, P3)) for dx in (-27, 27))
    wires += f"<path class='wire' d='M{P3[0] + 27} {P3[1] - 98} Q{530} {150} {560} {176}'/>"
    flag = ("<line x1='975' y1='122' x2='975' y2='52' stroke='#475569' stroke-width='2.5'/>"
            + ''.join(f"<rect x='976' y='{54 + k * 5.6:.1f}' width='46' height='5.6' fill='{'#006A4E' if k % 2 == 0 else '#FFCE00'}'/>" for k in range(5))
            + "<rect x='976' y='54' width='17' height='16.8' fill='#D21034'/><polygon points='984.5,57.5 986.1,61.6 990.3,61.6 986.9,64.1 988.2,68.2 984.5,65.6 980.8,68.2 982.1,64.1 978.7,61.6 982.9,61.6' fill='#FFFFFF'/>")
    mairie = ("<rect x='902' y='152' width='146' height='58' fill='#F8FAFC' stroke='#CBD5E1'/><polygon points='893,152 975,120 1057,152' fill='#E2E8F0' stroke='#CBD5E1'/>"
              + ''.join(f"<rect x='{914 + k * 26}' y='160' width='9' height='44' rx='2' fill='#E2E8F0'/>" for k in range(5))
              + "<rect x='962' y='176' width='26' height='34' rx='3' fill='#0F766E'/><rect x='896' y='208' width='158' height='6' fill='#CBD5E1'/>"
              + "<text x='975' y='147' text-anchor='middle' font-size='9' font-weight='700' fill='#475569' letter-spacing='2'>MAIRIE</text>")
    tower = ("<g stroke='#475569' stroke-width='3'><line x1='714' y1='206' x2='728' y2='138'/><line x1='768' y1='206' x2='754' y2='138'/>"
             "<line x1='720' y1='178' x2='762' y2='178' stroke-width='2'/></g>"
             "<rect x='704' y='92' width='74' height='50' rx='12' fill='#0EA5E9'/><path d='M704 104 Q741 78 778 104' fill='#38BDF8'/>"
             "<path d='M712 122 q8 -6 16 0 t16 0 t16 0 t16 0' fill='none' stroke='#E0F2FE' stroke-width='2'/>"
             "<path d='M778 128 H806 V176' fill='none' stroke='#64748B' stroke-width='4' stroke-linecap='round'/>"
             "<circle class='drop' cx='806' cy='184' r='4'/><circle class='drop' cx='806' cy='184' r='4' style='animation-delay:1.1s'/>")
    scene = (f"<svg viewBox='0 0 1200 250' preserveAspectRatio='xMidYMax slice' aria-hidden='true'>"
             f"<circle cx='1110' cy='52' r='34' fill='#FDE68A' opacity='.35'/><circle cx='1110' cy='52' r='22' fill='#FCD34D'/>"
             f"<path class='h1' d='M0 186 C160 146 300 168 460 156 S760 136 920 160 S1100 146 1200 166 V250 H0Z' fill='#BBF7D0'/>"
             f"<path class='h2' d='M0 212 C200 192 420 214 620 202 S1000 192 1200 210 V250 H0Z' fill='#86EFAC'/>"
             f"{wires}{pylon(*P1)}{pylon(*P2)}{pylon(*P3)}"
             f"{house(540, 206, d=.2)}{house(588, 208, roof='#C2410C', d=1.1)}{tree(645, 208)}{tree(690, 206, 11)}"
             f"{tower}{mairie}{flag}{house(1080, 210, d=.6)}{house(1126, 212, roof='#B45309', d=1.6)}{tree(866, 212, 12)}"
             f"<path d='M0 240 C300 226 640 248 1200 232' fill='none' stroke='#94A3B8' stroke-width='11'/>"
             f"<path d='M0 240 C300 226 640 248 1200 232' fill='none' stroke='#F8FAFC' stroke-width='1.6' stroke-dasharray='14 12'/></svg>")
    labels = [('5%', '9%', GO, 'fa-bolt', 'Électricité', f"{pfmt(e21, 1)} % des ménages"),
              ('41%', '30%', BL, 'fa-people-group', 'Population', f"{pfmt(P.pop2022.sum() / 1e6, 1)} M d’habitants"),
              ('55%', '6%', CY, 'fa-droplet', 'Eau', f"{int(P_ALL.ag_TdE.sum())} agences TdE"),
              ('74%', '6%', VI, 'fa-id-card', 'État civil', 'naissances, CNI')]
    st.markdown("<div class='scene'>" + scene + ''.join(
        f"<div class='lab' style='left:{x};top:{y};--c:{c};animation-delay:{.15 * k:.2f}s'><i class='fas {ic}'></i>{t}<span>{s}</span></div>"
        for k, (x, y, c, ic, t, s) in enumerate(labels)) + "</div>", unsafe_allow_html=True)

    # ---- 4. le constat : trois écarts, une mini-visualisation chacun
    st.markdown("<div class='sech'><div><div class='k'>01 · Le constat</div><h2>Trois écarts à combler</h2></div></div>", unsafe_allow_html=True)
    low3 = known21.nsmallest(4, 'elec_2021')
    bars = ''.join(f"<span>{r.nom}</span><span class='tr'><i style='--w:{max(r.elec_2021, 1.5):.1f}%;--c:{RD}'></i></span><b>{pfmt(r.elec_2021, 1)} %</b>" for r in low3.itertuples())
    bars += f"<span><b>National</b></span><span class='tr'><i style='--w:{e21:.1f}%;--c:{GO}'></i></span><b>{pfmt(e21, 1)} %</b>"
    shares = P.groupby('reg').pop2022.sum().sort_values(ascending=False) / P.pop2022.sum() * 100
    stack = ''.join(f"<i style='--w:{v:.2f}%;--c:{CM[k]};animation-delay:{.08 * j:.2f}s' title='{k} · {pfmt(v, 1)} %'></i>" for j, (k, v) in enumerate(shares.items()))
    leg = ''.join(f"<span style='--c:{CM[k]}'>{k} {pfmt(v, 0)} %</span>" for k, v in shares.items())
    tags = ''.join(f"<span class='no'>{n}</span>" for n in sans_ag.nom)
    ins = [(GO, '#FEF3C7', 'fa-bolt', 'Électricité', f"× {pfmt(ecart, 0)}", 'd’écart', 'entre préfectures extrêmes (2021)', f"<div class='bars'>{bars}</div>"),
           (CY, '#CFFAFE', 'fa-droplet', 'Guichets', str(len(sans_ag)), 'préfectures', 'sans aucune agence CEET ni TdE', f"<div class='tags'>{tags}</div>"),
           (BL, '#DBEAFE', 'fa-people-group', 'Population', pfmt(shares.get('Grand Lomé', 0), 0) + ' %', 'des habitants', 'vivent dans le Grand Lomé',
            f"<div class='stack'>{stack}</div><div class='leg'>{leg}</div>")]
    for i, (col, (c, s, ic, hd, big, unit, lead, viz)) in enumerate(zip(st.columns(3, gap='medium'), ins)):
        col.markdown(f"<div class='ins' style='--c:{c};--s:{s};animation-delay:{.1 * i:.1f}s'><div class='hd'><i class='fas {ic}'></i>{hd}</div>"
                     f"<div class='big'>{anim(big)}<small>{unit}</small></div><div class='lead' style='min-height:0'>{lead}</div><div class='viz'>{viz}</div></div>", unsafe_allow_html=True)

    # ---- 5. les neuf vues, en tuiles compactes
    st.markdown("<div class='sech'><div><div class='k'>02 · Explorer</div><h2>Neuf vues pour décider</h2></div></div>", unsafe_allow_html=True)
    MODS = [(1, 'fa-cube', '#047857', '#D1FAE5'), (2, 'fa-people-group', BL, '#DBEAFE'), (3, 'fa-chart-line', '#0F766E', '#CCFBF1'),
            (4, 'fa-bolt', GO, '#FEF3C7'), (5, 'fa-droplet', CY, '#CFFAFE'), (6, 'fa-id-card', VI, '#EDE9FE'),
            (7, 'fa-bullseye', RD, '#FFE4E6'), (8, 'fa-location-dot', '#B45309', '#FFEDD5'), (9, 'fa-clipboard-check', '#475569', '#F1F5F9')]
    for row in range(3):
        for col, (pg, ic, c, s) in zip(st.columns(3, gap='small'), MODS[row * 3:row * 3 + 3]):
            with col.container(key=f'mod{pg}'):
                st.markdown(f"<div class='mds' style='--c:{c};--s:{s}'><span class='ic'><i class='fas {ic}'></i></span>"
                            f"<div><span class='no'>{pg:02d}</span><b>{PAGES[pg]}</b></div></div>", unsafe_allow_html=True)
                st.button('Ouvrir  →', key=f'open_{pg}', on_click=go_page, args=(pg,), width='stretch')

    # ---- 6. ressources
    st.markdown(f"""<div class='endband'><div><div class='k'>Données ouvertes · décision publique</div><h3>Sept jeux de données croisés, chaque anomalie signalée</h3>
      <p>Volumes rapportés à la population, recensements comparés à découpage constant, indice de besoin réglable.</p></div>
      <div class='links'>
        <a href='{REPO_URL}' target='_blank'><i class='fab fa-github'></i><span>Code source</span><i class='fas fa-arrow-right go'></i></a>
        <a href='{REPO_URL}/tree/main/docs' target='_blank'><i class='fas fa-book'></i><span>Documentation</span><i class='fas fa-arrow-right go'></i></a>
        <a href='https://geoportail.gouv.tg' target='_blank'><i class='fas fa-globe'></i><span>geoportail.gouv.tg</span><i class='fas fa-arrow-right go'></i></a>
      </div></div>""", unsafe_allow_html=True)

# ================================================================== 01 · VUE 3D
elif nav == PAGES[1]:
    show = details('Détails · Vue 3D du territoire', [
        ('Contexte et objectifs', 'Le Togo compte 8,1 millions d’habitants (RGPH 2022), très inégalement répartis : le Grand Lomé en abrite 27 %. '
         'Cette vue résume en un écran où l’accès à l’électricité et aux guichets CEET / TdE manque, et pour combien de personnes.'),
        ('Lecture de la carte 3D', 'Chaque préfecture est un bloc. **Hauteur** : population, personnes sans électricité ou indice de besoin. '
         '**Couleur** : accès à l’électricité, indice de besoin ou densité d’agences. Les colonnes sont les agences (bleu : eau · TdE, ambre : électricité · CEET).'),
        ('Méthodologie', 'Personnes sans électricité = population 2022 × (1 − taux de l’année choisie). Indice de besoin : trois piliers notés '
         'de 0 à 100 (électricité 40 %, densité d’agences 30 %, couverture communale 30 %), réglables dans « Priorités et simulateur ».'),
        ('Sources', SOURCES_MD)])
    title_box('Le Togo en relief : population, électricité et besoin', 'Synthèse · ' + SUB, show, key='det1')
    weights = (st.session_state.get('w_e', 40), st.session_state.get('w_a', 30), st.session_state.get('w_c', 30))
    nd = need_frame(Pf, *weights)
    k, m = st.columns([3, 9], gap='small')
    with k:
        with st.container(key='card_k1'):
            kpi(st, pfmt(pop / 1e6, 2) + ' M', 'habitants en 2022', 'fa-people-group', PASTEL['bleu'])
            kpi(st, pfmt(NAT['elec'][str(elec_year)], 1) + ' %', f'accès national à l’électricité ({elec_year})', 'fa-bolt', PASTEL['peche'])
            kpi(st, pfmt(Pf.ag_total.sum() / pop * 1e5, 2), f"agences pour 100 000 hab. ({int(Pf.ag_total.sum())} au total)", 'fa-building-columns', PASTEL['eau'])
            kpi(st, str(int((Pf.ag_total == 0).sum())), 'préfectures sans aucune agence', 'fa-triangle-exclamation', PASTEL['rose'])
        with st.container(key='card_t1'):
            ctitle('Top 10 : préfectures au besoin le plus fort')
            st.dataframe(nd.head(10)[['nom', 'besoin']].rename(columns={'nom': 'Préfecture', 'besoin': 'Indice'}).round(1), hide_index=True, width='stretch', height=250)
    with m:
        with st.container(key='card_m1'):
            deck3d(Pf, Af, height=600, year=elec_year)
    a, b = st.columns(2, gap='small')
    with a:
        with st.container(key='card_c1'):
            ctitle(f'Électricité {elec_year} × agences : 4 zones d’action')
            med_elec = Pf[elec_col].median(); med_ag = Pf.ag_pour_100k.median()
            def _fig():
                fig = px.scatter(Pf, x=elec_col, y='ag_pour_100k', size='pop2022', color='reg', hover_name='nom', color_discrete_map=CM, size_max=40,
                                 hover_data={elec_col: ':.1f', 'ag_pour_100k': ':.2f', 'pop2022': ':,', 'reg': True},
                                 labels={elec_col: f'Accès à l’électricité {elec_year} (%)', 'ag_pour_100k': 'Agences pour 100 000 hab.', 'reg': 'Région'})
                fig.add_vline(x=med_elec, line_dash='dash', line_color='#6B7E91'); fig.add_hline(y=med_ag, line_dash='dash', line_color='#6B7E91')
                for x, y, xa, ya, text, color in [(.01, .02, 'left', 'bottom', 'PRIORITÉ DOUBLE', RD), (.01, .98, 'left', 'top', 'PRIORITÉ ÉLECTRICITÉ', GO),
                                                  (.99, .02, 'right', 'bottom', 'PRIORITÉ AGENCES', VI), (.99, .98, 'right', 'top', 'CONSOLIDER', GR)]:
                    fig.add_annotation(x=x, y=y, xref='paper', yref='paper', xanchor=xa, yanchor=ya, text=f'<b>{text}</b>', showarrow=False,
                                       font=dict(size=10, color=color), bgcolor='rgba(255,255,255,.8)')
                return style(fig, 360)
            st.plotly_chart(cfig(_fig), width='stretch')
            cdesc('Taille des bulles : population. Lignes pointillées : médianes des préfectures sélectionnées.')
    with b:
        with st.container(key='card_c2'):
            ctitle('Répartition nationale par région')
            Rf = Pf.groupby('reg').agg(pop=('pop2022', 'sum'), ag=('ag_total', 'sum'), sans=('sans_elec_reference', 'sum')).reset_index()
            mm = pd.melt(pd.DataFrame({'Région': Rf.reg, 'Population': Rf['pop'] / Rf['pop'].sum() * 100, 'Agences': Rf.ag / max(Rf.ag.sum(), 1) * 100,
                                       'Personnes sans électricité': Rf.sans / Rf.sans.sum() * 100}), id_vars='Région', var_name='Part', value_name='%')
            mm['etiquette'] = mm['%'].map(lambda v: pfmt(v, 0))
            def _fig():
                fig = px.bar(mm, x='Région', y='%', color='Part', barmode='group', color_discrete_sequence=[BL, CY, GO], text='etiquette')
                fig.update_traces(textposition='outside', cliponaxis=False, textfont=dict(size=10), textangle=0)
                fig.update_yaxes(title='Part du total national (%)', range=[0, mm['%'].max() * 1.2])
                return style(fig, 360)
            st.plotly_chart(cfig(_fig), width='stretch')
    cd = Pf[[elec_col, 'ag_pour_100k']].dropna()
    r = np.corrcoef(cd[elec_col], cd.ag_pour_100k)[0, 1] if len(cd) > 2 and cd.ag_pour_100k.nunique() > 1 else float('nan')
    signal(f"<b>Le signal.</b> Le Grand Lomé concentre {pfmt(P[P.region == 'DAGL'].pop2022.sum() / P.pop2022.sum() * 100, 0)} % des habitants. "
           f"La corrélation entre l’accès à l’électricité {elec_year} et la densité d’agences est de {pfmt(r, 2)} : améliorer l’un ne règle pas l’autre.")

# ================================================================== 02 · PROFIL DES TERRITOIRES
elif nav == PAGES[2]:
    show = details('Détails · Profil des territoires', [
        ('Contexte et objectifs', 'Comparer des territoires sans tenir compte de leur population fausse toute analyse d’accès. Cette vue montre le poids de chaque préfecture, '
         'commune et canton dans la population du pays.'),
        ('Méthodologie', 'La liste à plat du RGPH 2022 est reconstruite en hiérarchie région → préfecture → commune → canton ; chaque niveau est contrôlé comme somme du niveau inférieur '
         '(total : 8 095 498 habitants). Danyi 1 et Danyi 2 sont groupées dans la source : 116 unités communales pour 117 communes officielles.'),
        ('Sources', SOURCES_MD)])
    title_box('Profil démographique des territoires', 'Population · ' + SUB, show, key='det2')
    with st.expander('Affiner par commune et canton (vue démographique uniquement)', icon=':material/filter_alt:'):
        commune_labels = {f"{row.pref_nom} · {row.nom}": (row.prefecture, row.nom) for row in Cf.itertuples()}
        commune_options = sorted(commune_labels)
        st.session_state.f_communes = [v for v in st.session_state.get('f_communes', []) if v in commune_options]
        e1, e2 = st.columns(2)
        selected_communes = e1.multiselect('Communes', commune_options, key='f_communes', placeholder='Toutes les communes du périmètre')
        if selected_communes:
            chosen_keys = [commune_labels[label] for label in selected_communes]
            Cf_profile = Cf[Cf.apply(lambda row: (row.prefecture, row.nom) in chosen_keys, axis=1)].copy()
            K_options_base = Kf[Kf.apply(lambda row: (row.prefecture, row.commune) in chosen_keys, axis=1)].copy()
        else:
            Cf_profile = Cf.copy(); K_options_base = Kf.copy()
        canton_labels = {f"{row.prefecture} · {row.commune} · {row.canton}": (row.prefecture, row.commune, row.canton) for row in K_options_base.itertuples()}
        canton_options = sorted(canton_labels)
        st.session_state.f_cantons = [v for v in st.session_state.get('f_cantons', []) if v in canton_options]
        selected_cantons = e2.multiselect('Cantons', canton_options, key='f_cantons', placeholder='Tous les cantons des communes sélectionnées')
        if selected_cantons:
            chosen_cantons = [canton_labels[label] for label in selected_cantons]
            K_profile = K_options_base[K_options_base.apply(lambda row: (row.prefecture, row.commune, row.canton) in chosen_cantons, axis=1)].copy()
        else:
            K_profile = K_options_base
    k, c, m = grid()
    with k:
        with st.container(key='card_k2'):
            kpi(st, pfmt(K_profile['pop'].sum()), 'habitants dans le périmètre', 'fa-people-group', PASTEL['bleu'])
            kpi(st, pfmt(Cf_profile['pop'].median()), 'habitants par commune (médiane)', 'fa-city', PASTEL['eau'])
            kpi(st, pfmt(Pf.sort_values('pop2022', ascending=False).head(5).pop2022.sum() / pop * 100, 1) + ' %', 'de la population dans les 5 plus grandes préfectures', 'fa-chart-pie', PASTEL['peche'])
            kpi(st, f"{len(Cf_profile)} · {len(K_profile)}", 'communes · cantons affichés', 'fa-layer-group', PASTEL['violet'])
        with st.container(key='card_t2'):
            ctitle('Top 10 des communes les plus peuplées')
            st.dataframe(Cf_profile.nlargest(10, 'pop')[['nom', 'pop']].rename(columns={'nom': 'Commune', 'pop': 'Population'}), hide_index=True, width='stretch', height=250)
    with c:
        with st.container(key='card_c3'):
            ctitle('Répartition de la population')
            t1, t2, t3, t4 = st.tabs(['Préfectures', 'Communes', 'Cantons', 'Classements'], key='tabs_1', on_change='rerun')
            with t1:
                if t1.open:
                    def _fig():
                        fig = px.treemap(Pf, path=[px.Constant('Togo'), 'reg', 'nom'], values='pop2022', color='reg', color_discrete_map=CM | {'(?)': '#223'})
                        fig.update_traces(textinfo='label+percent root')
                        return style(fig, 470, False)
                    st.plotly_chart(cfig(_fig), width='stretch')
                    cdesc('Surface proportionnelle à la population 2022.')
            with t2:
                if t2.open:
                    def _fig():
                        fig = px.histogram(Cf_profile, x='pop', nbins=25, color_discrete_sequence=[BL], labels={'pop': 'Population de la commune'})
                        fig.add_vline(x=Cf_profile['pop'].median(), line_dash='dash', line_color=GO, annotation_text='médiane')
                        return style(fig, 470, False)
                    st.plotly_chart(cfig(_fig), width='stretch'); cdesc('Nombre de communes par tranche de population.')
            with t3:
                if t3.open:
                    def _fig():
                        fig = px.histogram(K_profile, x='pop', nbins=30, color_discrete_sequence=[VI], labels={'pop': 'Population du canton'})
                        fig.add_vline(x=K_profile['pop'].median(), line_dash='dash', line_color=GO, annotation_text='médiane')
                        return style(fig, 470, False)
                    st.plotly_chart(cfig(_fig), width='stretch'); cdesc('Les populations des cantons se réconcilient avec celles des communes.')
            with t4:
                if t4.open:
                    max_communes = min(25, len(Cf_profile))
                    if max_communes == 1:
                        n = 1; st.session_state.n_com = 1
                    else:
                        st.session_state.n_com = min(max(st.session_state.get('n_com', 10), 1), max_communes)
                        n = st.slider('Nombre de communes', 1, max_communes, key='n_com')
                    cols = {'nom': 'Commune', 'pref_nom': 'Préfecture', 'pop': 'Population'}
                    st.markdown('**Les moins peuplées**')
                    st.dataframe(Cf_profile.nsmallest(n, 'pop')[list(cols)].rename(columns=cols), hide_index=True, width='stretch', height=330)
    with m:
        with st.container(key='card_m2'):
            ctitle('Population 2022 par territoire')
            choro(Pf, 'pop2022', 'Habitants', 'Blues', 'm2', {'reg': True, 'pop2022': ':,.0f', 'part_pop_pct': ':.1f'}, kind='sum')
    tab = Pf[['nom', 'reg', 'pop2022', 'part_pop_pct', 'rang_pop', 'n_communes', 'n_cantons']].rename(columns={
        'nom': 'Préfecture', 'reg': 'Région', 'pop2022': 'Population 2022', 'part_pop_pct': 'Part du pays (%)', 'rang_pop': 'Rang',
        'n_communes': 'Communes', 'n_cantons': 'Cantons'}).sort_values('Rang')
    with st.expander('Profil de chaque préfecture (tableau complet)', icon=':material/table:'):
        st.dataframe(tab.round(1), hide_index=True, width='stretch'); csv_btn(tab, 'profil_prefectures.csv', 'dl_prof')
    signal(f"<b>Le signal.</b> Golfe et Agoé-Nyivé regroupent {pfmt(P[P.region == 'DAGL'].pop2022.sum() / P.pop2022.sum() * 100, 0)} % des Togolais ; cinq préfectures en abritent "
           f"{pfmt(P.sort_values('pop2022', ascending=False).head(5).pop2022.sum() / P.pop2022.sum() * 100, 0)} %. Les guichets ne peuvent pas être répartis à égalité par préfecture.")

# ================================================================== 03 · ÉVOLUTION
elif nav == PAGES[3]:
    show = details('Détails · Évolution 2010–2022', [
        ('Contexte et objectifs', 'Mesurer la dynamique démographique entre les recensements 2010 et 2022 pour anticiper les besoins en services.'),
        ('Méthodologie', 'Le découpage a changé entre les deux recensements. On compare donc des **unités équivalentes** : le Grand Lomé (Lomé et Golfe en 2010 ; '
         'Golfe et Agoé-Nyivé en 2022), Kpendjal avec Kpendjal-Ouest, Oti avec Oti-Sud. Le total 2010 retrouve exactement 6 191 155 habitants. '
         'Une croissance inférieure à 10 % ou supérieure à 55 % est marquée « atypique » (changement de limites probable).'),
        ('Projection', 'Projection tendancielle : rythme annuel 2010–2022 propre à chaque unité ou rythme national, sans effet de politique publique.'),
        ('Sources', SOURCES_MD)])
    title_box('Évolution de la population 2010–2022', 'Dynamique démographique · ' + SUB, show, key='det3')
    Uf = U[U.region.isin(Pf.region)].copy(); nat_g = (U.pop2022.sum() / U.pop2010.sum() - 1) * 100
    Uf['atypique'] = (Uf.croissance_pct < 10) | (Uf.croissance_pct > 55); Uf['gain'] = Uf.pop2022 - Uf.pop2010
    k, c, m = grid()
    with k:
        with st.container(key='card_k3'):
            kpi(st, pfmt(U.pop2010.sum() / 1e6, 2) + ' M', 'habitants en 2010', 'fa-users', PASTEL['gris'])
            kpi(st, pfmt(U.pop2022.sum() / 1e6, 2) + ' M', 'habitants en 2022', 'fa-people-group', PASTEL['bleu'])
            kpi(st, '+' + pfmt(nat_g, 1) + ' %', 'croissance entre les deux recensements', 'fa-arrow-trend-up', PASTEL['vert'])
            kpi(st, pfmt(((U.pop2022.sum() / U.pop2010.sum()) ** (1 / 12) - 1) * 100, 2) + ' %', 'croissance annuelle moyenne', 'fa-chart-line', PASTEL['jaune'])
        with st.container(key='card_t3'):
            ctitle('Unités à l’évolution atypique')
            st.dataframe(Uf[Uf.atypique].sort_values('croissance_pct')[['unite', 'croissance_pct']].rename(columns={'unite': 'Unité', 'croissance_pct': 'Croissance (%)'}).round(1),
                         hide_index=True, width='stretch', height=250)
    with c:
        with st.container(key='card_c4'):
            ctitle('Croissance par unité comparable')
            t1, t2 = st.tabs(['Par unité', 'Projection'], key='tabs_2', on_change='rerun')
            with t1:
                if t1.open:
                    mode = st.radio('Mesure', ['Croissance totale (%)', 'Croissance annuelle (%)', 'Habitants gagnés'], horizontal=True, key='mode_g')
                    col = {'Croissance totale (%)': 'croissance_pct', 'Croissance annuelle (%)': 'taux_annuel_pct'}.get(mode) or 'gain'
                    Uo = Uf.sort_values(col)
                    Uo = Uo.assign(Évolution=Uo.atypique.map({True: 'Atypique (limites modifiées ?)', False: 'Comparable'}))
                    def _fig():
                        fig = px.bar(Uo, x=col, y='unite', orientation='h', color='Évolution',
                                     color_discrete_map={'Comparable': CY, 'Atypique (limites modifiées ?)': GO},
                                     hover_data={'pop2010': ':,', 'pop2022': ':,', 'prefectures_2022': True, 'Évolution': False}, labels={'unite': '', col: mode})
                        if col == 'croissance_pct': fig.add_vline(x=nat_g, line_dash='dash', line_color=RD, annotation_text='moyenne nationale', annotation_position='bottom right', annotation_font=dict(size=10, color=RD))
                        fig.update_yaxes(tickfont=dict(size=9))
                        return style(fig, 520)
                    st.plotly_chart(cfig(_fig), width='stretch')
            with t2:
                if t2.open:
                    a, b = st.columns(2)
                    h = a.slider('Année cible', 2023, 2040, 2030, key='proj_year'); sc = b.radio('Hypothèse', ['Rythme propre à chaque unité', 'Rythme national uniforme'], key='proj_sc')
                    g = Uf.taux_annuel_pct / 100 if sc.startswith('Rythme propre') else pd.Series(((U.pop2022.sum() / U.pop2010.sum()) ** (1 / 12) - 1), index=Uf.index)
                    Uf['proj'] = Uf.pop2022 * (1 + g) ** (h - 2022)
                    pr = Uf.groupby('region').agg(a=('pop2022', 'sum'), p=('proj', 'sum')).reset_index(); pr['reg'] = pr.region.map(rname)
                    def _fig():
                        fig = go.Figure([go.Bar(x=pr.reg, y=pr.a, name='2022', marker_color=BL), go.Bar(x=pr.reg, y=pr.p, name=str(h), marker_color=CY)])
                        fig.update_layout(barmode='group')
                        return style(fig, 400)
                    st.plotly_chart(cfig(_fig), width='stretch')
                    cdesc(f"Total projeté en {h} : {pfmt(Uf.proj.sum() / 1e6, 2)} M d’habitants (scénario tendanciel).")
    with m:
        with st.container(key='card_m3'):
            ctitle('Croissance 2010–2022 (%)')
            choro(Pf, 'croissance_pct', 'Croissance (%)', 'Teal', 'm3', {'reg': True, 'croissance_pct': ':.1f', 'pop2022': ':,.0f'}, levels=('Préfecture',))
            cdesc('Préfectures d’une même unité comparable : même taux.')
    warn('Une croissance inférieure à 10 % ou supérieure à 55 % entre 2010 et 2022 peut signaler un changement de limites ou une différence de collecte : à vérifier avant toute décision.')
    with st.expander('Table de correspondance entre les deux découpages', icon=':material/table:'):
        t = Uf[['unite', 'region', 'prefectures_2022', 'pop2010', 'pop2022', 'croissance_pct', 'taux_annuel_pct']].rename(columns={
            'unite': 'Unité comparable', 'region': 'Région', 'prefectures_2022': 'Préfectures 2022', 'pop2010': 'Population 2010', 'pop2022': 'Population 2022',
            'croissance_pct': 'Croissance (%)', 'taux_annuel_pct': 'Taux annuel (%)'})
        st.dataframe(t.round(2), hide_index=True, width='stretch'); csv_btn(t, 'correspondance_2010_2022.csv', 'dl_cw')

# ================================================================== 04 · ÉLECTRICITÉ
elif nav == PAGES[4]:
    _k = P.dropna(subset=[elec_col]); wnat = (_k.pop2022 * _k[elec_col]).sum() / _k.pop2022.sum()   # taux national recalculé depuis les préfectures
    show = details('Détails · Accès à l’électricité', [
        ('Contexte et objectifs', f"Le taux national d’accès des ménages à l’électricité passe de 45,1 % en 2018 à 57,8 % en 2021, mais l’écart entre préfectures reste extrême. "
         'Cette vue identifie les territoires en retard, le nombre de personnes concernées et le rythme de rattrapage.'),
        ('Méthodologie', 'Personnes sans accès = population 2022 × (1 − taux de l’année choisie) : la population n’est connue que par les recensements '
         '2010 et 2022, on applique donc les taux 2018–2021 à la population 2022 (ordre de grandeur, pas un dénombrement). L’année d’atteinte de 95 % prolonge la tendance linéaire 2018–2021. '
         'Le Gini pondéré par la population mesure la concentration de l’accès (0 = égalité parfaite).'),
        ('Qualité des données', 'Deux taux publiés dépassent 100 % (Zio 2021 : 106,8 % ; Agoé-Nyivé 2019 : 106,5 %) : ils sont plafonnés à 100 %. '
         'Douze préfectures partagent leur taux avec une voisine (taux publiés par groupe). '
         f'Les taux préfectoraux pondérés par la population 2022 donnent {pfmt(wnat, 1)} % en {elec_year}, contre {pfmt(NAT["elec"][str(elec_year)], 1)} % publiés au niveau national : '
         'l’écart (2 à 3 points chaque année) vient de la pondération par la population 2022 plutôt que par les ménages de l’année, du plafonnement à 100 % et '
         'des taux publiés par groupe. Les cartes chiffrées citent le taux national publié ; les volumes de personnes sans accès reposent sur les taux préfectoraux.'),
        ('Sources', SOURCES_MD)])
    title_box('Accès des ménages à l’électricité', 'Électricité · CEET · ' + SUB, show, key='det4')
    known = Pf.dropna(subset=[elec_col])
    lo = known.loc[known[elec_col].idxmin()] if not known.empty else None
    hi = known.loc[known[elec_col].idxmax()] if not known.empty else None
    est = Pf.sans_elec_reference.sum(min_count=1)
    k, c, m = grid()
    with k:
        with st.container(key='card_k4'):
            kpi(st, pfmt(NAT['elec'][str(elec_year)], 1) + ' %', f'taux national {elec_year} (publié)', 'fa-bolt', PASTEL['ambre'])
            kpi(st, pfmt(est / 1e6, 2) + ' M' if pd.notna(est) else 'n.d.', f'personnes sans accès (taux {elec_year} × population 2022)', 'fa-plug-circle-xmark', PASTEL['peche'])
            kpi(st, pfmt(lo[elec_col], 1) + ' %' if lo is not None else 'n.d.', f'taux le plus bas : {lo.nom}' if lo is not None else 'aucun taux disponible', 'fa-arrow-down', PASTEL['rose'])
            kpi(st, str(int((known[elec_col] < 25).sum())), 'préfectures sous 25 % d’accès', 'fa-triangle-exclamation', PASTEL['jaune'])
        with st.container(key='card_t4'):
            ctitle('Top 10 des préfectures les moins électrifiées')
            st.dataframe(known.nsmallest(10, elec_col)[['nom', elec_col]].rename(columns={'nom': 'Préfecture', elec_col: f'{elec_year} (%)'}).round(1), hide_index=True, width='stretch', height=250)
    with c:
        with st.container(key='card_c5'):
            ctitle('Taux d’électrification')
            t0, t1, t2, t3 = st.tabs(['Animation 2018 → 2021', 'Classement', 'Progression 2018–2021', 'Inégalités'], key='tabs_3', on_change='rerun')
            with t0:
                if t0.open:
                    ea = Pf.melt(id_vars=['nom', 'reg', 'pop2022'], value_vars=[f'elec_{y}' for y in range(2018, 2022)], var_name='Année', value_name='Taux')
                    ea['Année'] = ea.Année.str[-4:]
                    # chaque préfecture garde sa ligne à toutes les années : une ligne absente puis ajoutée casse la transition (barre noire)
                    ea['Taux publié'] = ea.Taux.map(lambda v: 'non publié' if pd.isna(v) else pfmt(v, 1) + ' %')
                    absents = [f'{r.nom} ({r.Année})' for r in ea[ea.Taux.isna()].itertuples()]
                    ea['Taux'] = ea.Taux.fillna(.01)  # longueur invisible : avec 0, la barre se déforme en apparaissant
                    order = list(Pf.sort_values('elec_2021', na_position='first').nom)
                    def _fig():
                        fig = px.bar(ea, x='Taux', y='nom', orientation='h', animation_frame='Année', color='Taux', range_x=[0, 100], range_color=[0, 100],
                                     color_continuous_scale=['#7A1F0E', '#C2410C', '#F59E0B', '#FCD34D', '#FEF9C3'], hover_data={'Taux': False, 'Taux publié': True, 'pop2022': ':,', 'reg': True},
                                     labels={'Taux': 'Accès à l’électricité (%)', 'nom': '', 'pop2022': 'Population', 'reg': 'Région'})
                        fig.update_yaxes(categoryorder='array', categoryarray=order, tickfont=dict(size=9))
                        fig.update_xaxes(side='top', title_standoff=6)  # axe en haut : le curseur des années garde le bas pour lui
                        fig.update_coloraxes(showscale=False)
                        fig = style(fig, max(460, len(Pf) * 15), False)
                        if fig.layout.updatemenus:
                            fig.layout.updatemenus[0].buttons[0].args[1].update(frame=dict(duration=900, redraw=True), transition=dict(duration=650, easing='cubic-in-out'))
                            fig.update_layout(updatemenus=[dict(fig.layout.updatemenus[0].to_plotly_json(), x=0, y=-.04, bgcolor='#BBF7D0', bordercolor='#BBF7D0', font=dict(color='#064E3B'))],
                                              sliders=[dict(fig.layout.sliders[0].to_plotly_json(), currentvalue=dict(prefix='Année : ', font=dict(size=14, color='#005566')), pad=dict(t=40))])
                        return fig
                    st.plotly_chart(cfig(_fig), width='stretch', key='el_anim')
                    cdesc('Appuyez sur ▶ : chaque barre progresse de 2018 à 2021. Préfectures triées selon le taux 2021.'
                          + (f" Taux non publié, barre laissée vide : {', '.join(absents)}." if absents else ''))
            with t1:
                if t1.open:
                    a, b = st.columns(2)
                    mes = a.radio('Mesure', [f'Taux d’accès {elec_year} (%)', 'Personnes sans accès'], horizontal=True, key='el_mes')
                    nn = b.slider('Préfectures affichées', 5, 39, 15, key='el_n')
                    col, asc = (elec_col, True) if mes.startswith('Taux') else ('sans_elec_reference', False)
                    d = Pf.sort_values(col, ascending=asc).head(nn)
                    def _fig():
                        fig = px.bar(d, x=col, y='nom', orientation='h', color='reg', color_discrete_map=CM, labels={col: mes, 'nom': '', 'reg': 'Région'})
                        fig.update_yaxes(autorange='reversed')
                        return style(fig, max(380, nn * 22))
                    st.plotly_chart(cfig(_fig), width='stretch')
            with t2:
                if t2.open:
                    sel_p = st.multiselect('Préfectures à comparer', sorted(Pf.nom), default=list(Pf.sort_values(elec_col).nom.head(3)) + list(Pf.sort_values(elec_col).nom.tail(1)), key='el_cmp', placeholder='Choisir des préfectures')
                    if sel_p:
                        d = Pf[Pf.nom.isin(sel_p)].melt(id_vars='nom', value_vars=[f'elec_{y}' for y in range(2018, 2022)], var_name='Année', value_name='Taux'); d['Année'] = d.Année.str[-4:]
                        def _fig():
                            fig = px.line(d, x='Année', y='Taux', color='nom', markers=True, labels={'Taux': 'Accès (%)', 'nom': ''})
                            return style(fig, 400)
                        st.plotly_chart(cfig(_fig), width='stretch')
            with t3:
                if t3.open:
                    people = Pf.pop2022 * Pf[elec_col] / 100
                    g2 = weighted_gini(Pf.pop2022, people); ep, es = weighted_lorenz(Pf.pop2022, people)
                    def _fig():
                        f = go.Figure([go.Scatter(x=[0, 1], y=[0, 1], line=dict(dash='dash', color='#6B7E91'), name='Égalité parfaite'),
                                       go.Scatter(x=ep, y=es, name='Électricité', line=dict(color=GO, width=3), fill='tonexty', fillcolor='rgba(184,117,0,.16)')])
                        f.update_layout(xaxis_title='Part cumulée de la population', yaxis_title='Part cumulée des personnes avec accès')
                        return style(f, 380)
                    st.plotly_chart(cfig(_fig), width='stretch')
                    cdesc(f"Courbe de Lorenz pondérée · Gini = {pfmt(g2, 2) if np.isfinite(g2) else 'n.d.'} ; écart entre préfectures extrêmes × {pfmt(known[elec_col].max() / known[elec_col].min(), 0) if len(known) else 'n.d.'}.")
    with m:
        with st.container(key='card_m4'):
            ctitle(f'Accès à l’électricité {elec_year} (%)')
            choro(Pf, elec_col, 'Accès (%)', THEME_SCALES['electricite'], 'm4', {'reg': True, elec_col: ':.1f', 'pop2022': ':,.0f'})
    missing = Pf[elec_col].isna()
    if missing.any(): warn(f"Taux électrique {elec_year} indisponible pour {', '.join(Pf.loc[missing, 'nom'])} : ces territoires sont exclus des classements qui en dépendent.")
    pj_columns = ['nom', 'reg', 'elec_2018'] + ([elec_col] if elec_year != 2018 else []) + ['elec_pente_pt_an', 'elec_annee_95']
    pj = Pf[pj_columns].copy()
    pj['Année 95 %'] = pj.elec_annee_95.map(lambda x: 'jamais au rythme actuel' if pd.isna(x) else ('déjà atteint' if x <= 2021 else (str(int(round(x))) if x < 2100 else 'après 2100')))
    pj = pj.rename(columns={'nom': 'Préfecture', 'reg': 'Région', 'elec_2018': '2018 (%)', elec_col: f'{elec_year} (%)', 'elec_pente_pt_an': 'Gain (points/an)'}).drop(columns='elec_annee_95')
    with st.expander('En quelle année chaque préfecture atteindrait 95 % au rythme 2018–2021 ?', icon=':material/table:'):
        st.dataframe(pj.sort_values('2018 (%)').round(1), hide_index=True, width='stretch'); csv_btn(pj, 'projection_electricite.csv', 'dl_el')
    warn('Taux plafonnés à 100 % (Zio 2021, Agoé-Nyivé 2019) et taux partagés par groupe de préfectures (Lacs/Bas-Mono, Ogou/Anié, Haho/Moyen-Mono, Sotouboua/Mô, '
         'Kpendjal/Kpendjal-Ouest, Oti/Oti-Sud). La projection repose sur 4 points : un ordre de grandeur, pas une prévision.')

# ================================================================== 05 · AGENCES
elif nav == PAGES[5]:
    show = details('Détails · Agences CEET et TdE', [
        ('Contexte et objectifs', 'Les agences de la CEET (électricité) et de la Togolaise des Eaux (eau) sont les guichets où les citoyens accèdent à ces services. '
         'Cette vue mesure leur densité et leur répartition par rapport à la population.'),
        ('Méthodologie', '93 agences géolocalisées (59 TdE, 34 CEET), relevés de décembre 2024. Par défaut, les agences en service et au statut non renseigné sont retenues (89) ; '
         'les 4 chantiers sont exclus. Densité = agences / population × 100 000. Une commune est « couverte » si elle compte au moins une agence.'),
        ('Limites', 'La distance au guichet et la capacité des agences ne sont pas mesurées.'), ('Sources', SOURCES_MD)])
    title_box('Agences CEET et TdE : où l’accès aux guichets manque', 'Eau · TdE et électricité · CEET · ' + SUB, show, key='det5')
    k, c, m = grid()
    with k:
        with st.container(key='card_k5'):
            kpi(st, str(int(Pf.ag_total.sum())), f"agences retenues ({int(Pf.ag_TdE.sum())} TdE · {int(Pf.ag_CEET.sum())} CEET)", 'fa-building-columns', PASTEL['ciel'])
            kpi(st, f"{int(Pf.communes_couvertes.sum())} / {int(Pf.communes.sum())}", 'communes disposant d’au moins une agence', 'fa-map-pin', PASTEL['eau'])
            kpi(st, str(int(Pf.communes_2op.sum())), 'communes avec les deux opérateurs', 'fa-handshake', PASTEL['bleu'])
            kpi(st, str(int((Pf.ag_total == 0).sum())), f"préfectures sans agence · {int((Pf.ag_CEET == 0).sum())} sans CEET", 'fa-triangle-exclamation', PASTEL['rose'])
        with st.container(key='card_t5'):
            ctitle('Top 10 des préfectures les moins desservies')
            st.dataframe(Pf.sort_values(['ag_pour_100k', 'pop2022'], ascending=[True, False]).head(10)[['nom', 'ag_pour_100k']].rename(columns={'nom': 'Préfecture', 'ag_pour_100k': 'Pour 100 000'}).round(2),
                         hide_index=True, width='stretch', height=250)
    with c:
        with st.container(key='card_c6'):
            ctitle('Densité et répartition des guichets')
            t1, t2, t3 = st.tabs(['Moins desservies', 'Inégalités', 'Tableau complet'], key='tabs_4', on_change='rerun')
            with t1:
                if t1.open:
                    d = Pf.sort_values('ag_pour_100k').head(20)
                    def _fig():
                        fig = px.bar(d, x='ag_pour_100k', y='nom', orientation='h', color='reg', color_discrete_map=CM, labels={'ag_pour_100k': 'Agences pour 100 000 hab.', 'nom': '', 'reg': 'Région'})
                        fig.update_yaxes(autorange='reversed')
                        return style(fig, 500)
                    st.plotly_chart(cfig(_fig), width='stretch')
            with t2:
                if t2.open:
                    g1 = weighted_gini(Pf.pop2022, Pf.ag_total); ap, ash = weighted_lorenz(Pf.pop2022, Pf.ag_total)
                    trace = go.Scatter(x=ap, y=ash, name='Agences', line=dict(color=CY, width=3), fill='tonexty', fillcolor='rgba(0,127,155,.16)') if np.isfinite(g1) else go.Scatter(x=[0, 1], y=[0, 0], name='Aucune agence', line=dict(color=CY, width=3))
                    def _fig():
                        f = go.Figure([go.Scatter(x=[0, 1], y=[0, 1], line=dict(dash='dash', color='#6B7E91'), name='Égalité parfaite'), trace])
                        f.update_layout(xaxis_title='Part cumulée de la population', yaxis_title='Part cumulée des agences')
                        return style(f, 400)
                    st.plotly_chart(cfig(_fig), width='stretch')
                    if np.isfinite(g1): cdesc(f'Courbe de Lorenz pondérée · Gini des agences = {pfmt(g1, 2)} (0 = égalité parfaite).')
                    else: warn('Le Gini ne peut pas être calculé sans agence dans la sélection.')
            with t3:
                if t3.open:
                    tb = Pf[['nom', 'reg', 'pop2022', 'ag_TdE', 'ag_CEET', 'ag_total', 'ag_pour_100k', 'hab_par_agence', 'communes', 'communes_couvertes']].rename(columns={
                        'nom': 'Préfecture', 'reg': 'Région', 'pop2022': 'Population', 'ag_TdE': 'TdE', 'ag_CEET': 'CEET', 'ag_total': 'Total', 'ag_pour_100k': 'Pour 100 000',
                        'hab_par_agence': 'Hab. par agence', 'communes': 'Communes', 'communes_couvertes': 'Couvertes'}).sort_values('Pour 100 000')
                    st.dataframe(tb.round(2), hide_index=True, width='stretch', height=420); csv_btn(tb, 'agences_par_prefecture.csv', 'dl_ag')
    with m:
        with st.container(key='card_m5'):
            ctitle('Cartographie des agences')
            couche = st.radio('Couche', ['Agences (points)', 'Densité par préfecture'], horizontal=True, key='m5_couche')
            if couche.startswith('Densité'):
                choro(Pf, 'ag_pour_100k', 'Agences / 100 000 hab.', THEME_SCALES['agences'], 'm5', {'reg': True, 'ag_pour_100k': ':.2f', 'ag_total': True},
                      kind=('ratio', 'ag_total', 'pop2022', 1e5), height=520)
            elif Af.empty:
                st.info('Aucune agence ne correspond aux filtres.')
            else:
                fond = st.radio('Fond', ['Satellite', 'Plan'], horizontal=True, key='m5p_fond')
                def _fig():
                    fig = px.scatter_map(Af.assign(Service=Af.operateur.map({'TdE': 'TdE · eau', 'CEET': 'CEET · électricité'})), lat='lat', lon='lon', color='Service',
                                         hover_name='etab_nom', hover_data={'nom_pref': True, 'statut': True, 'lat': False, 'lon': False},
                                         color_discrete_map={'TdE · eau': '#38BDF8', 'CEET · électricité': '#FBBF24'}, labels={'nom_pref': 'Préfecture', 'statut': 'Statut'},
                                         zoom=MAP_ZOOM, center={'lat': 8.62, 'lon': 0.98})
                    fig.update_traces(marker=dict(size=11, opacity=.95))
                    basemap(style(fig, 520), fond); fig.update_layout(margin=dict(l=0, r=0, t=0, b=0), legend=dict(orientation='h', y=.99, yanchor='top', x=.01, bgcolor='rgba(255,255,255,.9)', title=dict(text='')))
                    return fig
                st.plotly_chart(cfig(_fig), width='stretch', key='m5_points', config=MAPCFG)

# ================================================================== 06 · ÉTAT CIVIL ET IDENTITÉ
elif nav == PAGES[6]:
    show = details('Détails · État civil et identité', [
        ('Contexte et objectifs', 'L’enregistrement des naissances et la délivrance des pièces d’identité conditionnent l’accès à de nombreux autres services publics.'),
        ('Méthodologie', 'Séries nationales : état civil 2014–2019 (11 indicateurs, par sexe) et documents d’identité 2014–2022. Une valeur nulle, ou plus de 8 fois au-dessus '
         'ou en dessous de la médiane de sa série, est marquée comme aberrante (croix rouge) et exclue des conclusions. Les taux pour 1 000 habitants utilisent une population '
         'interpolée exponentiellement entre 2010 et 2022.'),
        ('Repère territorial modélisé', 'Aucune donnée n’est ventilée par territoire. La carte répartit le total national au prorata de la population 2022 : c’est une estimation, '
         'pas une observation locale.'), ('Sources', SOURCES_MD)])
    title_box('État civil et pièces d’identité', 'État civil et identité · ' + SUB, show, key='det6')
    y0, y1 = yrs; v = I.set_index('Date'); CNI = 'Cartes Nationales d’identité'
    e45 = E[(E.sexe == 'Total') & E.indicateur.str.contains('dans les délais de 45 jours') & ~E.indicateur.str.contains('non retirés')].set_index('Date').Value
    k, c, m = grid()
    with k:
        with st.container(key='card_k6'):
            kpi(st, pfmt(v.loc[2022, CNI]), f"CNI produites en 2022 (pic 2019 : {pfmt(v.loc[2019, CNI])})", 'fa-id-card', PASTEL['violet'])
            kpi(st, '−' + pfmt((1 - v.loc[2022, CNI] / v.loc[2019, CNI]) * 100, 0) + ' %', 'CNI entre 2019 et 2022', 'fa-arrow-trend-down', PASTEL['rose'])
            kpi(st, pfmt(v.loc[2022, 'Passeports']), f"passeports en 2022 (+{pfmt((v.loc[2022, 'Passeports'] / v.loc[2014, 'Passeports'] - 1) * 100, 0)} % depuis 2014)", 'fa-passport', PASTEL['bleu'])
            if {2015, 2019} <= set(e45.index):
                kpi(st, pfmt((e45[2019] / e45[2015] - 1) * 100, 0) + ' %', 'naissances enregistrées dans les 45 jours (2015 → 2019)', 'fa-baby', PASTEL['jaune'])
        with st.container(key='card_t6'):
            ctitle('Valeurs aberrantes détectées')
            an = E[E.anomalie & (E.sexe == 'Total')][['indicateur', 'Date', 'Value']].copy(); an['indicateur'] = an.indicateur.map(ec_court)
            st.markdown("<div class='anlist'>" + ''.join(f"<div><b>{r.indicateur}</b><span>{int(r.Date)} · {pfmt(r.Value, 0)}</span></div>" for r in an.itertuples())
                        + '</div>', unsafe_allow_html=True)
    with c:
        with st.container(key='card_c7'):
            ctitle('Séries nationales')
            t1, t2, t3 = st.tabs(['État civil', 'Documents d’identité', 'CNI'], key='tabs_5', on_change='rerun')
            with t1:
                if t1.open:
                    ind = sorted(E.indicateur.unique()); lab = {i: ec_court(i) for i in ind}
                    dflt = [i for i in ind if 'dans les délais de 45 jours' in i and 'non retirés' not in i] + [i for i in ind if i.startswith('Nombre de jugements supplétifs')][:1]
                    ch = st.multiselect('Indicateurs', ind, default=dflt, format_func=lambda x: lab[x], key='ec_ind', placeholder='Choisir des indicateurs')
                    sx = st.radio('Détail', ['Total', 'Par sexe'], horizontal=True, key='ec_sx')
                    d = E[E.indicateur.isin(ch) & E.Date.between(y0, y1) & E.Value.notna()]; d = d[d.sexe == 'Total'] if sx == 'Total' else d[d.sexe.isin(['Homme', 'Femme'])]
                    if d.empty: st.info('Sélectionnez au moins un indicateur.')
                    else:
                        d = d.assign(serie_lbl=d.indicateur.map(ec_court) + np.where(d.serie_double, ' (série ' + d.serie.astype(str) + ')', ''))
                        def _fig():
                            fig = px.line(d, x='Date', y='Value', color='serie_lbl', line_dash='sexe' if sx != 'Total' else None, markers=True, hover_data={'indicateur': True, 'serie_lbl': False}, labels={'indicateur': 'Indicateur officiel', 'Value': 'Nombre', 'Date': '', 'serie_lbl': ''})
                            ad = d[d.anomalie]
                            if len(ad): fig.add_trace(go.Scatter(x=ad.Date, y=ad.Value, mode='markers', marker=dict(symbol='x', size=14, color=RD), name='Valeur aberrante'))
                            fig.update_xaxes(dtick=1)
                            return style(fig, 400)
                        st.plotly_chart(cfig(_fig), width='stretch')
            with t2:
                if t2.open:
                    d = I[I.Date.between(y0, y1)]
                    mes = st.radio('Mesure', ['Nombre de documents', 'Pour 1 000 habitants'], horizontal=True, key='id_mes')
                    def _fig():
                        if mes.startswith('Nombre'):
                            f = go.Figure([go.Bar(x=d.Date, y=d[CNI], name='CNI', marker_color=VI), go.Bar(x=d.Date, y=d['Passeports'], name='Passeports', marker_color=BL),
                                           go.Bar(x=d.Date, y=d['Cartes professionnelles'], name='Cartes professionnelles', marker_color='#A78BFA')]); f.update_layout(barmode='stack')
                        else:
                            f = go.Figure([go.Scatter(x=d.Date, y=d.CNI_pour_1000, name='CNI pour 1 000 hab.', mode='lines+markers', line=dict(color=VI, width=3)),
                                           go.Scatter(x=d.Date, y=d.Passeports_pour_1000, name='Passeports pour 1 000 hab.', mode='lines+markers', line=dict(color=BL, width=3))])
                        f.update_xaxes(dtick=1)
                        return style(f, 420)
                    st.plotly_chart(cfig(_fig), width='stretch')
            with t3:
                if t3.open:
                    def _fig():
                        f = px.line(I, x='Date', y=CNI, markers=True, color_discrete_sequence=[RD], labels={CNI: 'CNI produites', 'Date': ''})
                        f.update_traces(connectgaps=False)  # 2021 non publiée : la courbe s'interrompt au lieu de relier 2020 à 2022
                        f.update_xaxes(dtick=1)
                        return style(f, 420, False)
                    st.plotly_chart(cfig(_fig), width='stretch'); cdesc('CNI et cartes professionnelles non publiées pour 2021 : la courbe s’interrompt.')
    with m:
        with st.container(key='card_m6'):
            ctitle('Repère territorial modélisé')
            birth = E.loc[E.indicateur.astype(str).str.contains('45 jours', case=False, na=False) & E.indicateur.astype(str).str.contains('enfants', case=False, na=False), 'indicateur'].drop_duplicates().tolist()
            cni_column = next(column for column in I.columns if column.startswith('Cartes Nationales'))
            opts = ({'Naissances (45 j)': ('civil', birth[0])} if birth else {}) | {'Cartes nationales d’identité': ('identite', cni_column), 'Passeports': ('identite', 'Passeports')}
            a, b = st.columns([3, 2])
            selected_series = a.selectbox('Série nationale', list(opts), key='territorial_series'); kind, scol = opts[selected_series]
            sd = E[E.indicateur.eq(scol) & E.sexe.eq('Total') & ~E.anomalie & E.Date.between(y0, y1)][['Date', 'Value']].dropna() if kind == 'civil' else \
                I.loc[I.Date.between(y0, y1), ['Date', scol]].rename(columns={scol: 'Value'}).dropna()
            years = sorted(sd.Date.unique().tolist())
            if not years: st.info('Aucune valeur exploitable pour cette série dans la période sélectionnée.')
            else:
                yy = b.selectbox('Année', years, index=len(years) - 1, key='territorial_year')
                obs = sd.loc[sd.Date.eq(yy), 'Value']
                if len(obs) != 1: st.error('La série nationale contient plusieurs valeurs pour cette année ; aucune allocation ambiguë n’est affichée.')
                else:
                    total = float(obs.iloc[0]); alloc = allocate_national_total_by_population(total, P)
                    terr = alloc.merge(P[['prefecture', 'nom', 'reg', 'region', 'pop2022']], on='prefecture', validate='one_to_one')
                    st_terr = terr[terr.prefecture.isin(Pf.prefecture)].copy()
                    choro(st_terr, 'volume_modele', 'Volume estimé', THEME_SCALES['modele'], 'm6', {'reg': True, 'pop2022': ':,.0f', 'volume_modele': ':,.0f'}, kind='sum', height=430)
                    cdesc(f"Total national {int(yy)} : {pfmt(total)} · réparti au prorata de la population 2022 (estimation, pas une observation locale).")
                    tbl = st_terr[['nom', 'reg', 'pop2022', 'part_population_pct', 'volume_modele']].rename(columns={'nom': 'Préfecture', 'reg': 'Région', 'pop2022': 'Population 2022',
                        'part_population_pct': 'Part de la population (%)', 'volume_modele': 'Volume réparti (estimation)'}).sort_values('Volume réparti (estimation)', ascending=False)
                    csv_btn(tbl.round(2), 'repartition_indicative_etat_civil_identite.csv', 'dl_territorial_series')
    warn('Valeurs aberrantes (ex. 438 210 mort-nés hors formations sanitaires en 2015, 0 naissance enregistrée en 2016, 2018 et 2019) conservées mais exclues des conclusions. '
         'Le libellé « enfants scolarisés sans acte de naissance » apparaît deux fois avec des ordres de grandeur différents (≈ 360 000 puis ≈ 2 500).')

# ================================================================== 07 · PRIORITÉS ET SIMULATEUR
elif nav == PAGES[7]:
    show = details('Détails · Priorités et simulateur', [
        ('Contexte et objectifs', 'Orienter l’implantation de nouveaux guichets et l’électrification vers les territoires où le manque est le plus fort.'),
        ('Indice de besoin', 'Trois piliers notés de 0 à 100 : l’accès à l’électricité et la densité d’agences (plafonnée au 95e centile) sont ramenés sur 0–100 '
         '(min-max : la préfecture la plus basse du périmètre vaut 0, la plus haute 100) ; la couverture des communes est déjà un pourcentage et reste telle quelle '
         '(part des communes ayant au moins une agence). Indice d’accès = moyenne pondérée ; besoin = 100 − accès. Seule la proportion entre les poids compte '
         '(100/100/30 équivaut à 43/43/13 %). Les poids sont réglables : le choix des priorités appartient aux décideurs.'),
        ('Périmètre', 'L’indice est relatif aux préfectures sélectionnées : en filtrant une région, ses préfectures sont comparées entre elles '
         '(la moins électrifiée de la région vaut 0), pas au pays entier. Pour un classement national, gardez « Toutes les régions ».'),
        ('Robustesse', '5 000 pondérations tirées au hasard (loi de Dirichlet, graine 42) : part des tirages où chaque préfecture est 1re ou dans le top 5. '
         'Kpendjal-Ouest et Akébou sont dans le top 5 dans 100 % des cas.'),
        ('Simulateur', 'Agences nécessaires = ⌈objectif × population / 100 000⌉ ; à créer = nécessaires − existantes. Ordre de grandeur : distance et coût non pris en compte.'),
        ('Recommandations', '1. Électrifier en priorité les préfectures sous 10 %. 2. Ouvrir une agence dans chaque préfecture qui n’en a aucune. 3. Couvrir les communes sans guichet '
         '(agences mobiles, points relais). 4. Mutualiser les guichets CEET et TdE. 5. Publier l’état civil et la production de CNI par préfecture.'), ('Sources', SOURCES_MD)])
    title_box('Où renforcer les services publics en premier ?', 'Aide à la décision · ' + SUB, show, key='det7')
    with st.container(key='card_p7'):
        a, b, c2, d2 = st.columns(4)
        we = a.slider('Poids électricité', 0, 100, 40, key='w_e'); wa = b.slider('Poids densité d’agences', 0, 100, 30, key='w_a')
        wc = c2.slider('Poids couverture des communes', 0, 100, 30, key='w_c'); tgt = d2.slider('Objectif : agences / 100 000 hab.', 0.5, 5.0, 1.5, 0.1, key='tgt')
    d = need_frame(Pf, we, wa, wc)
    if len(Pf) < 39:
        warn(f'Classement relatif aux {len(Pf)} préfectures sélectionnées : les notes électricité et agences sont recalculées sur ce périmètre. '
             'Pour un classement national, choisissez « Toutes les régions ».')
    sim = Pf.copy(); sim['necessaire'] = np.ceil(tgt * sim.pop2022 / 1e5); sim['a_creer'] = (sim.necessaire - sim.ag_total).clip(lower=0).astype(int)
    k, c, m = grid()
    with k:
        with st.container(key='card_k7'):
            top = d.dropna(subset=['besoin']).iloc[0] if d.besoin.notna().any() else None
            kpi(st, f"{top.nom} · {pfmt(top.besoin, 0)}" if top is not None else 'n.d.', 'besoin le plus fort (indice sur 100)', 'fa-bullseye', PASTEL['rose'])
            kpi(st, str(int((d.top5_pct >= 99.95).sum())), 'préfectures dans le top 5 quelles que soient les pondérations', 'fa-shield-halved', PASTEL['jaune'])
            kpi(st, str(int(sim.a_creer.sum())), f'agences à créer pour {pfmt(tgt, 1)} / 100 000 hab.', 'fa-screwdriver-wrench', PASTEL['vert'])
            kpi(st, f"{int((sim.ag_pour_100k < tgt).sum())} / {len(sim)}", 'préfectures sous l’objectif', 'fa-triangle-exclamation', PASTEL['gris'])
        with st.container(key='card_t7'):
            ctitle('Top 10 : priorités et robustesse')
            st.dataframe(d.head(10)[['nom', 'besoin', 'top5_pct']].rename(columns={'nom': 'Préfecture', 'besoin': 'Indice', 'top5_pct': 'Top 5 (%)'}).round(0), hide_index=True, width='stretch', height=250)
    with c:
        with st.container(key='card_c8'):
            ctitle('Priorisation des territoires')
            t1, t2, t3, t4 = st.tabs(['Indice de besoin', 'Robustesse', 'Simulateur', 'Recommandations'], key='tabs_6', on_change='rerun')
            with t1:
                if t1.open:
                    nn = st.slider('Préfectures affichées', 5, 39, 12, key='n_pri')
                    def _fig():
                        f = px.bar(d.head(nn), x='besoin', y='nom', orientation='h', color='reg', color_discrete_map=CM, labels={'besoin': 'Indice de besoin (0–100)', 'nom': '', 'reg': 'Région'})
                        f.update_yaxes(autorange='reversed')
                        return style(f, max(380, nn * 24))
                    st.plotly_chart(cfig(_fig), width='stretch')
            with t2:
                if t2.open:
                    robust = d.nlargest(10, 'top5_pct').sort_values('top5_pct')
                    def _fig():
                        f = px.bar(robust, x='top5_pct', y='nom', orientation='h', color='reg', color_discrete_map=CM, text='top5_pct', labels={'top5_pct': 'Présente dans le top 5 (%)', 'nom': '', 'reg': 'Région'})
                        f.update_traces(texttemplate='%{text:.0f} %', textposition='outside', cliponaxis=False); f.update_xaxes(range=[0, 118])
                        return style(f, 420)
                    st.plotly_chart(cfig(_fig), width='stretch'); cdesc('Part de 5 000 pondérations aléatoires où la préfecture est dans le top 5.')
            with t3:
                if t3.open:
                    dd = sim[sim.a_creer > 0].sort_values('a_creer', ascending=False).head(20)
                    if dd.empty: st.success('Toutes les préfectures atteignent déjà cet objectif.')
                    else:
                        def _fig():
                            f = px.bar(dd, x='a_creer', y='nom', orientation='h', color='reg', color_discrete_map=CM, labels={'a_creer': 'Agences à créer', 'nom': '', 'reg': 'Région'})
                            f.update_yaxes(autorange='reversed')
                            return style(f, max(380, len(dd) * 22))
                        st.plotly_chart(cfig(_fig), width='stretch')
            with t4:
                if t4.open:
                    ze = Pf[Pf[elec_col] < 10]; za = Pf[Pf.ag_total == 0]; cm = int(Pf.communes.sum() - Pf.communes_couvertes.sum())
                    recs = [(f"Électrifier en priorité les préfectures à moins de 10 % ({elec_year})", f"{len(ze)} préfectures, {pfmt(ze.pop2022.sum())} habitants : {', '.join(ze.sort_values(elec_col).nom.head(5))}", f"Taux d’accès {elec_year} par préfecture"),
                            ('Ouvrir une première agence dans chaque préfecture sans agence', f"{len(za)} préfectures : {', '.join(za.nom)}", f'Préfectures sans agence : de {len(za)} à 0'),
                            ('Couvrir les communes sans guichet (agences mobiles, points relais)', f"{cm} communes sur {int(Pf.communes.sum())} sans agence CEET ou TdE", 'Communes couvertes'),
                            ('Mutualiser les guichets CEET et TdE', f"Seules {int(Pf.communes_2op.sum())} communes ont les deux opérateurs", 'Communes avec guichet commun'),
                            ('Ventiler l’état civil et la production de CNI par préfecture', 'Les séries actuelles sont nationales et contiennent des valeurs aberrantes', 'Séries territoriales publiées chaque année')]
                    for n, (t, pf, sv) in enumerate(recs, 1):
                        st.markdown(f"<div class='sig'><b>{n}. {t}</b><br><span style='color:#4A5568'>{pf}</span><br><span style='color:{TEAL};font-size:.8rem;font-weight:600'>Indicateur de suivi : {sv}</span></div>", unsafe_allow_html=True)
    with m:
        with st.container(key='card_m7'):
            ctitle('Indice de besoin (0 = faible, 100 = fort)')
            choro(d, 'besoin', 'Indice de besoin', THEME_SCALES['besoin'], 'm7', {'reg': True, 'besoin': ':.1f', 'top5_pct': ':.0f'})
    t = d[['nom', 'reg', 'pop2022', elec_col, 'ag_pour_100k', 'couverture_communes_pct', 'besoin', 'premier_pct', 'top5_pct']].rename(columns={
        'nom': 'Préfecture', 'reg': 'Région', 'pop2022': 'Population', elec_col: f'Électricité {elec_year} (%)', 'ag_pour_100k': 'Agences / 100 000',
        'couverture_communes_pct': 'Communes couvertes (%)', 'besoin': 'Indice de besoin', 'premier_pct': '1re (% des tirages)', 'top5_pct': 'Top 5 (% des tirages)'})
    with st.expander('Tableau complet : indice, robustesse et simulation', icon=':material/table:'):
        st.dataframe(t.round(1), hide_index=True, width='stretch'); csv_btn(t, 'indice_besoin.csv', 'dl_idx')
        ts = sim[['nom', 'reg', 'pop2022', 'ag_total', 'ag_pour_100k', 'necessaire', 'a_creer']].rename(columns={'nom': 'Préfecture', 'reg': 'Région', 'pop2022': 'Population',
            'ag_total': 'Agences', 'ag_pour_100k': 'Pour 100 000', 'necessaire': 'Agences nécessaires', 'a_creer': 'À créer'}).sort_values('À créer', ascending=False)
        csv_btn(ts, 'simulation_agences.csv', 'dl_sim')
    warn('Ces priorités découlent d’écarts mesurés dans les données ouvertes. Elles ne démontrent pas de lien causal et leurs cibles sont à valider avec les autorités.')

# ================================================================== 08 · FICHE TERRITOIRE
elif nav == PAGES[8]:
    show = details('Détails · Fiche territoire', [
        ('Contexte et objectifs', 'Donner à un élu, un agent public ou un citoyen une vue complète de sa préfecture : population, communes, électricité, agences et rang de besoin.'),
        ('Méthodologie', 'Les percentiles situent la préfecture parmi celles du périmètre filtré (50 = médiane). Le rang de besoin utilise les poids réglés dans « Priorités et simulateur ».'),
        ('Sources', SOURCES_MD)])
    names = sorted(Pf.nom); default_name = 'Kozah' if 'Kozah' in names else names[0]
    if st.session_state.get('fiche') not in names: st.session_state.fiche = default_name
    title_box(f"Fiche territoire · {st.session_state.fiche}", 'Profil complet d’une préfecture · ' + SUB, show, key='det8')
    k, c, m = grid()
    with k:
        with st.container(key='card_k8'):
            name = st.selectbox('Préfecture', names, key='fiche', placeholder='Choisir une préfecture'); r = Pf[Pf.nom == name].iloc[0]; reg_df = Pf[Pf.region == r.region]
            kpi(st, pfmt(r.pop2022), f"habitants · {pfmt(r.part_pop_pct, 1)} % du pays · rang {int(r.rang_pop)}/39", 'fa-people-group', PASTEL['bleu'])
            kpi(st, pfmt(r[elec_col], 1) + ' %' if pd.notna(r[elec_col]) else 'n.d.', f"électricité {elec_year} (national {pfmt(NAT['elec'][str(elec_year)], 1)} %)", 'fa-bolt', PASTEL['peche'])
            kpi(st, str(int(r.ag_total)), f"agences · {pfmt(r.ag_pour_100k, 2)} pour 100 000 hab.", 'fa-building-columns', PASTEL['eau'])
            kpi(st, f"{int(r.communes_couvertes)} / {int(r.communes)}", f"communes avec agence · {int(r.n_cantons)} cantons", 'fa-map-pin', PASTEL['violet'])
        with st.container(key='card_t8'):
            ctitle('Communes de la préfecture')
            st.dataframe(C[C.prefecture == r.prefecture][['nom', 'pop']].rename(columns={'nom': 'Commune', 'pop': 'Population'}), hide_index=True, width='stretch', height=210)
    with c:
        with st.container(key='card_c9'):
            ctitle('Position et évolution')
            t1, t2, t3 = st.tabs(['Position nationale', 'Électricité 2018–2021', 'Agences'], key='tabs_7', on_change='rerun')
            with t1:
                if t1.open:
                    cats = ['Accès électricité', 'Agences / hab.', 'Couverture communes', 'Population']; pct = lambda s, val: (s <= val).mean() * 100
                    vals = [pct(Pf[elec_col], r[elec_col]) if pd.notna(r[elec_col]) else np.nan, pct(Pf.ag_pour_100k, r.ag_pour_100k), pct(Pf.couverture_communes_pct, r.couverture_communes_pct), pct(Pf.pop2022, r.pop2022)]
                    def _fig():
                        f = go.Figure([go.Scatterpolar(r=vals + [vals[0]], theta=cats + [cats[0]], fill='toself', name=name, line=dict(color=TEAL)),
                                       go.Scatterpolar(r=[50] * 5, theta=cats + [cats[0]], name='Médiane', line=dict(color='#6F86A8', dash='dash'))])
                        f.update_layout(polar=dict(radialaxis=dict(range=[0, 100], gridcolor='#DEE2E6'), angularaxis=dict(gridcolor='#DEE2E6'), bgcolor='rgba(0,0,0,0)', domain=dict(x=[.14, .86], y=[0, .9])), legend=dict(y=1.02, yanchor='bottom', x=.5, xanchor='center'))
                        return style(f, 420)
                    st.plotly_chart(cfig(_fig), width='stretch'); cdesc('Percentile parmi les préfectures du périmètre (50 = médiane).')
            with t2:
                if t2.open:
                    xs = list(range(2018, elec_year + 1)); y = [f'elec_{year}' for year in xs]
                    def _fig():
                        f = go.Figure([go.Scatter(x=xs, y=r[y].values.astype(float), name=name, line=dict(color=TEAL, width=3), mode='lines+markers'),
                                       go.Scatter(x=xs, y=reg_df[y].mean().values, name='Moyenne régionale', line=dict(color=GO, dash='dash')),
                                       go.Scatter(x=xs, y=[NAT['elec'][str(year)] for year in xs], name='National', line=dict(color='#6F86A8', dash='dot'))])
                        f.update_xaxes(dtick=1)
                        return style(f, 420)
                    st.plotly_chart(cfig(_fig), width='stretch')
            with t3:
                if t3.open:
                    ga = Af[Af.nom_pref == name][['etab_nom', 'operateur', 'commune_nom_bdd', 'statut']].rename(columns={'etab_nom': 'Agence', 'operateur': 'Opérateur', 'commune_nom_bdd': 'Commune', 'statut': 'Statut'})
                    if ga.empty: st.info('Aucune agence CEET ou TdE recensée dans cette préfecture.')
                    else: st.dataframe(ga, hide_index=True, width='stretch', height=400)
    with m:
        with st.container(key='card_m8'):
            ctitle(f'{name} sur la carte')
            fond = st.radio('Fond', ['Satellite', 'Plan'], horizontal=True, key='m8_fond')
            geom = next(f['geometry'] for f in GEO['features'] if f['properties']['prefecture'] == r.prefecture)
            pts = np.array([pt for poly in (geom['coordinates'] if geom['type'] == 'MultiPolygon' else [geom['coordinates']]) for pt in poly[0]])
            span = max(np.ptp(pts[:, 0]), np.ptp(pts[:, 1]))
            one = Pf[Pf.prefecture == r.prefecture].assign(sel=1)
            def _fig():
                fig = px.choropleth_map(one, geojson=GEO, locations='prefecture', featureidkey='properties.prefecture', color='sel', hover_name='nom',
                                        hover_data={'sel': False, 'pop2022': ':,.0f'}, color_continuous_scale=['#FACC15', '#FACC15'],
                                        center={'lat': float(pts[:, 1].mean()), 'lon': float(pts[:, 0].mean())}, zoom=float(np.clip(8.9 - np.log2(max(span, .05) / .35), 6.5, 10)))
                fig.update_traces(marker_opacity=.28, marker_line_color='#FACC15', marker_line_width=3); fig.update_coloraxes(showscale=False)
                ga2 = Af[Af.nom_pref == name].dropna(subset=['lat', 'lon'])
                for op, colr in (('TdE', '#38BDF8'), ('CEET', '#FBBF24')):
                    g = ga2[ga2.operateur == op]
                    if len(g): fig.add_trace(go.Scattermap(lat=g.lat, lon=g.lon, mode='markers', marker=dict(size=12, color=colr), name=op, text=g.etab_nom, hoverinfo='text'))
                basemap(style(fig, 520), fond); fig.update_layout(margin=dict(l=0, r=0, t=0, b=0), legend=dict(orientation='h', y=.99, yanchor='top', x=.01, bgcolor='rgba(255,255,255,.9)', title=dict(text='')))
                return fig
            st.plotly_chart(cfig(_fig), width='stretch', key='m8_map', config=MAPCFG)
    current_weights = (st.session_state.get('w_e', 40), st.session_state.get('w_a', 30), st.session_state.get('w_c', 30))
    rank = pd.Series(calculate_need_index(Pf, elec_col, current_weights), index=Pf.index).rank(ascending=False, method='min').loc[r.name]
    rank_text = f"rang {int(rank)} dans les préfectures sélectionnées" if pd.notna(rank) else "rang non calculable (taux électrique indisponible)"
    elec_text = pfmt(r[elec_col], 1) + ' %' if pd.notna(r[elec_col]) else 'donnée indisponible'
    signal(f"<b>Lecture.</b> {name} ({rname(r.region)}) compte {pfmt(r.pop2022)} habitants, avec un accès à l’électricité de {elec_text} en {elec_year} et "
           f"{pfmt(r.ag_pour_100k, 2)} agence(s) pour 100 000 habitants. Son indice de besoin la place au {rank_text} (1 = besoin le plus fort).")
    if r.elec_partage: warn('Le taux d’électricité de cette préfecture est partagé avec une ou plusieurs préfectures voisines (groupe : ' + r.groupe_elec.title() + ').')
    csv_btn(pd.DataFrame([r.drop(['nom', 'reg'])]), f'fiche_{name}.csv', 'dl_fiche')

# ================================================================== 09 · MÉTHODE ET QUALITÉ
else:
    show = details('Détails · Méthode et qualité', [('Documentation', f"La documentation complète (thématique, 28 KPIs, choix techniques) est disponible dans le dossier `docs/` du [dépôt du projet]({REPO_URL})."),
                                                    ('Sources', SOURCES_MD)])
    title_box('Méthode et qualité des données', 'Transparence · ' + SUB, show, key='det9')
    a, b = st.columns([7, 5], gap='small')
    with a:
        with st.container(key='card_q1'):
            ctitle('Comment les chiffres sont construits')
            st.markdown("""**Découpage 2022.** La liste à plat du recensement 2022 est reconstruite en hiérarchie région → préfecture → commune → canton. Contrôles réussis : somme des communes = préfecture, somme des préfectures = région, somme des régions = 8 095 498 habitants. Le plus grand écart entre communes (× 35,4) retrouve le chiffre de l’énoncé.

**Découpage 2010.** Le recensement 2010 compte 36 préfectures et la commune de Lomé ; la somme reproduit exactement les 6 191 155 habitants. Trois regroupements rendent les deux recensements comparables : *Grand Lomé*, *Kpendjal et Kpendjal-Ouest*, *Oti et Oti-Sud*.

**Électricité.** Taux publiés par groupe de préfectures (2018 à 2021), rattachés aux 39 préfectures de 2022. Le nombre de personnes sans accès est une estimation (taux appliqué à la population 2022).

**Cartographie.** Contours OCHA/HDX Togo COD-AB (2020, CC BY-IGO), harmonisés aux 39 préfectures du RGPH 2022 : « Lomé Commune » rattachée à Golfe, « Plaine du Mô » à Mô. Fond satellite Esri World Imagery ou fond plan Carto / OpenStreetMap (connexion internet requise).

**Agences.** 93 agences géolocalisées (59 TdE, 34 CEET) rattachées aux préfectures et communes par leur nom. Les agences en construction ou inachevées sont exclues des indicateurs par habitant.

**État civil et identité.** Séries nationales. Le repère territorial est une allocation au prorata de la population 2022, sans information locale.

**Indice de besoin.** Trois piliers de 0 à 100 : électricité et densité d’agences (plafonnée au 95e centile) ramenées sur 0–100 par min-max sur le périmètre sélectionné, couverture des communes en pourcentage brut ; poids réglables, robustesse testée sur 5 000 pondérations aléatoires (graine fixe).""")
    with b:
        with st.container(key='card_q2'):
            ctitle('Charte graphique thématique')
            st.markdown(''.join(f"<span class='chip'><i style='background:{c}'></i>{t}</span>" for t, c in [('Eau · agences TdE', THEME['eau']), ('Électricité · CEET', THEME['electricite']),
                        ('État civil et identité', THEME['etat_civil']), ('Population', THEME['population']), ('Alerte, besoin fort', THEME['alerte']), ('Progrès', THEME['progres'])]), unsafe_allow_html=True)
            cdesc('Gabarit aligné sur le portail analyse.geoportail.gouv.tg : cartes KPI pastel, bandeau titre et bouton « Détails », police Century Gothic, couleur d’action #005566.')
        with st.container(key='card_q3'):
            ctitle('Sources')
            htable(pd.DataFrame([('Population 2022', 'observationdata-kwwolwb (1).csv'), ('Population 2010', 'observationdata-sapxctg.csv'), ('Accès à l’électricité', 'observationdata-puncgpd.csv'),
                                       ('Agences CEET', 'file-agences-ceet-23-12-2024-11-06-42.csv'), ('Agences TdE', 'file-agences-togolaise-des-eaux-tde-19-12-2024-17-48-23.csv'),
                                       ('État civil', 'observationdata-vrsicxf.csv'), ('Documents d’identité', 'observationdata-fsemhj.csv'), ('Contours préfectoraux', 'OCHA/HDX Togo COD-AB, 2020 · CC BY-IGO')],
                                      columns=['Thème', 'Fichier']))
    with st.container(key='card_q4'):
        ctitle('Alertes qualité')
        q = pd.DataFrame([('Population 2022', 'Libellé « TOTOAL AVE » (Avé) et deux communes numérotées Amou 2 et Est-Mono 1 en double', 'Corrigés (Avé, Amou 3, Est-Mono 3)'),
                          ('Population 2022', 'Danyi 1 et Danyi 2 groupées en une ligne (116 unités communales au lieu de 117)', 'Signalé ; ventilation non inventée'),
                          ('Croissance 2010–2022', 'Wawa +0,3 %, Agou +1,1 %, Danyi +3,9 % ; Zio +68 %, Cinkassé +64 %, Tchamba +52 %', 'Marqués « atypiques » : changement de limites possible'),
                          ('Électricité', 'Taux partagés par groupes de préfectures ; nombre d’abonnés 2021 absent', 'Taux partagé signalé dans la fiche territoire'),
                          ('Électricité', 'Taux supérieurs à 100 % : Zio 2021 (106,8 %) et Agoé-Nyivé 2019 (106,5 %)', 'Plafonnés à 100 %'),
                          ('Agences', 'Statut inconnu pour 8 agences TdE et 7 CEET ; 4 en construction ou inachevées', 'Statuts inconnus conservés, chantiers exclus'),
                          ('État civil', 'Valeurs aberrantes (2015, 2016, 2018, 2019) et libellé dupliqué', 'Marquées et exclues des conclusions'),
                          ('Documents d’identité', 'CNI et cartes professionnelles absentes en 2021', 'Aucune valeur inventée'),
                          ('État civil, identité', 'Séries nationales uniquement', 'Allocation au prorata de la population, explicitement modélisée')],
                         columns=['Jeu de données', 'Problème repéré', 'Traitement'])
        htable(q)

if FIRST_RUN:
    splash_done(time.perf_counter() - _T0)
footer()
