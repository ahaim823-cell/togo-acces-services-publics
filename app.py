import json
from pathlib import Path

import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from lib import (
    AN,
    BL,
    CY,
    GO,
    GR,
    RD,
    VI,
    CSS,
    THEME,
    THEME_SCALES,
    REGCOL,
    REGNAME,
    csv_btn,
    head,
    kpi,
    load,
    pfmt,
    rname,
    signal,
    style,
    apply_agency_filters,
    allocate_national_total_by_population,
    weighted_gini,
    weighted_lorenz,
    calculate_need_index,
    need_score_components,
    warn,
)

ROOT = Path(__file__).resolve().parent
ASSET_DIR = ROOT / 'assets'

st.set_page_config(page_title='Togo · Accès aux services publics', layout='wide', initial_sidebar_state='expanded')
st.markdown(CSS, unsafe_allow_html=True)

D = load()
P, A, C, K, R, U, E, I = D['P'], D['A'], D['C'], D['K'], D['R'], D['U'], D['E'], D['I']
GEO = D['GEO']

with open(AN / 'national.json', encoding='utf-8') as fh:
    NAT = json.load(fh)

PAGES=['01 · Synthèse','02 · Profil des territoires','03 · Évolution 2010–2022','04 · Accès aux services','05 · État civil et identité','06 · Priorités et simulateur','07 · Fiche territoire','08 · Méthode et qualité']
TOUR=[(0,"Le constat : 8,1 millions d’habitants, des écarts d’accès extrêmes d’une préfecture à l’autre."),(1,"Les territoires n’ont pas le même poids : une commune peut être 35 fois plus peuplée qu’une autre."),
 (2,"Le découpage a changé depuis 2010 : nous comparons des unités équivalentes pour ne pas fausser la croissance."),(3,"Électricité et agences : deux inégalités différentes, qui ne se recoupent presque pas."),
 (4,"État civil et identité : des séries nationales, avec les valeurs aberrantes signalées."),(5,"Où agir en premier ? Réglez les poids et simulez le nombre d’agences à créer."),(6,"Chaque préfecture a sa fiche, avec son rang et son profil.")]
def go_page(i): st.session_state.nav=PAGES[i]
def start_tour(): st.session_state.tour=0; go_page(0)
def step(d):
    t=st.session_state.tour+d
    if 0<=t<len(TOUR): st.session_state.tour=t; go_page(TOUR[t][0])
def stop_tour(): st.session_state.tour=None
def reset():
    for k,v in dict(f_reg=[],f_pref=[],f_op=['TdE','CEET'],f_st=['En service','Non renseigné'],f_years=(2014,2022),f_elec_year=2021,f_communes=[],f_cantons=[]).items(): st.session_state[k]=v
for k,v in dict(f_reg=[],f_pref=[],f_op=['TdE','CEET'],f_st=['En service','Non renseigné'],f_years=(2014,2022),f_elec_year=2021,f_communes=[],f_cantons=[],tour=None,nav=PAGES[0]).items(): st.session_state.setdefault(k,v)
with st.sidebar:
    st.image(str(ASSET_DIR / 'logo.png'),width=150); st.markdown("<div class='kick'>Administration territoriale · Défi 2</div>",unsafe_allow_html=True); st.markdown('### Accès aux services publics')
    st.caption('Observer les écarts. Cibler les territoires. Rapprocher les services.')
    nav=st.radio('Navigation',PAGES,key='nav'); st.button('Lancer le parcours guidé · 2 min',on_click=start_tour,width='stretch')
    st.markdown("<div class='kick' style='margin-top:1rem'>Filtres</div>",unsafe_allow_html=True)
    regs=st.multiselect('Régions',[rname(r) for r in REGNAME],key='f_reg',placeholder='Toutes les régions')
    popts=sorted(P[P.reg.isin(regs)].nom if regs else P.nom); st.session_state.f_pref=[x for x in st.session_state.f_pref if x in popts]
    prefs=st.multiselect('Préfectures',popts,key='f_pref',placeholder='Toutes les préfectures')
    ops=st.multiselect('Opérateur des agences',['TdE','CEET'],key='f_op'); sts=st.multiselect('Statut des agences',['En service','Non renseigné','En construction','Inachevé'],key='f_st')
    elec_year=st.selectbox('Année de référence (électricité)',[2018,2019,2020,2021],key='f_elec_year')
    yrs=st.slider('Période (état civil, identité)',2014,2022,key='f_years'); st.button('Réinitialiser les filtres',on_click=reset,width='stretch')
    st.caption('Sources : recensements 2010 et 2022, accès à l’électricité 2018–2021, agences CEET et TdE, état civil, documents d’identité. Données ouvertes du Togo.')
mask=pd.Series(True,index=P.index)
if regs: mask&=P.reg.isin(regs)
if prefs: mask&=P.nom.isin(prefs)
Pf=P[mask].copy()
Af=A[A.operateur.isin(ops)&A.statut.isin(sts)&A.nom_pref.isin(Pf.nom)].copy()
Pf=apply_agency_filters(Pf,Af,C,ops)
elec_col=f'elec_{elec_year}'
Pf['sans_elec_reference']=Pf.pop2022*(1-Pf[elec_col]/100)
Cf=C[C.prefecture.isin(Pf.prefecture)]
Kf=K[K.prefecture.isin(Pf.prefecture)].copy()
if Pf.empty: st.warning('Aucune préfecture ne correspond aux filtres.'); st.stop()
if st.session_state.tour is not None:
    t=st.session_state.tour; st.markdown(f"<div class='tour'><b>Parcours guidé · étape {t+1}/{len(TOUR)}</b> — {TOUR[t][1]}</div>",unsafe_allow_html=True)
    b=st.columns([1,1,1,6]); b[0].button('← Précédent',on_click=step,args=(-1,),disabled=t==0); b[1].button('Suivant →',on_click=step,args=(1,),disabled=t==len(TOUR)-1); b[2].button('Quitter',on_click=stop_tour)
pop=Pf.pop2022.sum(); sel=f"{len(Pf)} préfecture(s) sélectionnée(s)" if len(Pf)<39 else 'ensemble du pays'
filter_labels=[]
if regs: filter_labels.append(f"Régions : {', '.join(regs)}")
if prefs: filter_labels.append(f"Préfectures : {len(prefs)}")
filter_labels.append(f"Opérateurs : {', '.join(ops) if ops else 'aucun'}")
filter_labels.append(f"Électricité : {elec_year}")
filter_labels.append(f"Période : {yrs[0]}–{yrs[1]}")
st.markdown(f"<div class='context-strip'><b>{sel}</b><span>·</span><span>{' · '.join(filter_labels)}</span></div>",unsafe_allow_html=True)
CM={rname(k):v for k,v in REGCOL.items()}

def prefecture_choropleth(data, value_column, title, colorbar_title, hover_data, colorscale='YlGnBu'):
    fig=px.choropleth_map(
        data,
        geojson=GEO,
        locations='prefecture',
        featureidkey='properties.prefecture',
        color=value_column,
        hover_name='nom',
        hover_data=hover_data,
        color_continuous_scale=SCALE_STOPS.get(colorscale,colorscale),
        labels={value_column:colorbar_title},
        map_style='carto-positron',
        center={'lat':8.55,'lon':0.95},
        zoom=6.1,
        title=title,
    )
    fig.update_traces(marker_line_color='#FFFFFF',marker_line_width=1.1,marker_opacity=.88)
    return style(fig,620,False)

SCALE_STOPS={
    'Blues':['#DCEAF7','#9CC3E4','#4A8FC8','#173F7A'],
    'YlOrBr':['#FFF3B8','#FDC34C','#E07A12','#8A3A06'],
    'PuBu':['#ECE7F2','#A6BDDB','#3690C0','#034E7B'],
    'OrRd':['#FDE6CC','#FC9F6E','#E0452F','#8E0B0B'],
    'Teal':['#D3EEEA','#7CC7BF','#2A9289','#0B5550'],
    'Purples':['#E7E1F2','#B3A4D8','#7C64B8','#43307F'],
}

def _hex_rgb(value):
    value=value.lstrip('#'); return [int(value[i:i+2],16) for i in (0,2,4)]

def ramp(values, stops):
    """Couleur RGB interpolée pour chaque valeur ; gris neutre si la valeur manque."""
    values=pd.to_numeric(pd.Series(values),errors='coerce'); rgb=[_hex_rgb(s) for s in stops]
    lo,hi=values.min(),values.max(); span=(hi-lo) if pd.notna(hi) and hi>lo else 1
    colors=[]
    for v in values:
        if pd.isna(v): colors.append([190,198,206,150]); continue
        t=min(max((v-lo)/span,0),1)*(len(rgb)-1); i=min(int(t),len(rgb)-2); f=t-i
        colors.append([round(rgb[i][k]+(rgb[i+1][k]-rgb[i][k])*f) for k in range(3)]+[225])
    return colors

def legend_bar(stops, lo_label, hi_label, title):
    st.markdown(f"<div class='legend3d'><span class='lt'>{title}</span><span>{lo_label}</span><span class='bar' style='background:linear-gradient(90deg,{','.join(stops)})'></span><span>{hi_label}</span></div>",unsafe_allow_html=True)

def territory_3d(data, elec_column, year):
    """Carte 3D : chaque préfecture est extrudée selon un indicateur et colorée selon un autre."""
    import pydeck as pdk
    height_options={'Population 2022':'pop2022','Personnes sans électricité (estimation)':'sans_elec_reference','Indice de besoin (0–100)':'besoin'}
    color_options={f'Accès à l’électricité {year}':(elec_column,'YlOrBr','%'),'Indice de besoin (0–100)':('besoin','OrRd',''),'Agences pour 100 000 hab.':('ag_pour_100k','PuBu','')}
    a,b,c=st.columns([2,2,1.3])
    h_label=a.selectbox('Hauteur des blocs',list(height_options),key='d3_h')
    c_label=b.selectbox('Couleur des blocs',list(color_options),key='d3_c')
    show_agencies=c.toggle('Agences CEET / TdE',value=True,key='d3_ag')
    weights=(st.session_state.get('w_e',40),st.session_state.get('w_a',30),st.session_state.get('w_c',30))
    d=data.copy(); d['besoin']=calculate_need_index(d,elec_column,weights)
    h_col=height_options[h_label]; c_col,scale,unit=color_options[c_label]
    hv=pd.to_numeric(d[h_col],errors='coerce'); hmax=hv.max() if pd.notna(hv.max()) and hv.max()>0 else 1
    d['elev']=(hv.fillna(0)/hmax*110000+1500).round()
    d['couleur']=ramp(d[c_col],SCALE_STOPS[scale])
    fmt=lambda v,dec=0,suf='':'n.d.' if pd.isna(v) else pfmt(v,dec)+suf
    rows=[]
    features={f['properties']['prefecture']:f['geometry'] for f in GEO['features']}
    for rec in d.itertuples():
        geom=features.get(rec.prefecture)
        if geom is None: continue
        polys=geom['coordinates'] if geom['type']=='MultiPolygon' else [geom['coordinates']]
        for poly in polys:
            rows.append({'polygon':poly[0],'elev':float(rec.elev),'couleur':rec.couleur,'nom':rec.nom,
                'l1':f"Région {rec.reg} · {fmt(rec.pop2022)} habitants (2022)",
                'l2':f"Accès à l’électricité {year} : {fmt(getattr(rec,elec_column),1,' %')}",
                'l3':f"Agences pour 100 000 hab. : {fmt(rec.ag_pour_100k,2)}",
                'l4':f"Personnes sans électricité (est.) : {fmt(rec.sans_elec_reference)}",
                'l5':f"Indice de besoin : {fmt(rec.besoin,1)} / 100"})
    layers=[pdk.Layer('PolygonLayer',rows,get_polygon='polygon',get_elevation='elev',get_fill_color='couleur',
        get_line_color=[255,255,255,200],line_width_min_pixels=1,extruded=True,wireframe=False,pickable=True,auto_highlight=True,
        highlight_color=[16,36,61,120],material={'ambient':.55,'diffuse':.6,'shininess':40,'specularColor':[60,64,70]})]
    if show_agencies and not Af.empty:
        ag=Af[['lat','lon','operateur','etab_nom','nom_pref']].dropna(subset=['lat','lon']).copy()
        ag['couleur']=ag.operateur.map({'TdE':_hex_rgb(CY)+[255],'CEET':_hex_rgb(GO)+[255]})
        ag['l1']=np.where(ag.operateur.eq('TdE'),'Agence TdE · eau','Agence CEET · électricité')
        ag['l2']='Préfecture : '+ag.nom_pref.astype(str)
        ag=ag.rename(columns={'etab_nom':'nom'})[['lat','lon','couleur','nom','l1','l2']].assign(l3='',l4='',l5='')
        layers.append(pdk.Layer('ColumnLayer',ag.to_dict('records'),get_position=['lon','lat'],get_elevation=30000,radius=1900,
            get_fill_color='couleur',pickable=True,auto_highlight=True,extruded=True))
    view=pdk.ViewState(latitude=8.0,longitude=0.95,zoom=6.85,pitch=55,bearing=-12,min_zoom=5.5,max_zoom=11)
    tooltip={'html':"<b style='font-size:14px'>{nom}</b><br/>{l1}<br/>{l2}<br/>{l3}<br/>{l4}<br/>{l5}",
        'style':{'backgroundColor':'#10243D','color':'#FFFFFF','fontSize':'12px','borderRadius':'6px','padding':'10px'}}
    st.pydeck_chart(pdk.Deck(layers=layers,initial_view_state=view,tooltip=tooltip,map_style=None),height=600)
    cv=pd.to_numeric(d[c_col],errors='coerce')
    legend_bar(SCALE_STOPS[scale],fmt(cv.min(),1,' '+unit if unit else ''),fmt(cv.max(),1,' '+unit if unit else ''),c_label)
    st.caption(f"Hauteur proportionnelle à « {h_label} ». Faites glisser pour pivoter (clic droit ou Ctrl + glisser), molette pour zoomer, survolez un bloc pour ses chiffres. Colonnes : agences TdE (bleu, eau) et CEET (ambre, électricité). Gris : donnée indisponible.")

# ------------------------------------------------------------------ 01
if nav==PAGES[0]:
    head('Synthèse',"Huit millions de Togolais, des services très inégalement répartis",f'Périmètre : {sel}')
    c=st.columns(5); kpi(c[0],pfmt(pop/1e6,2)+' M','habitants en 2022 (recensement)'); kpi(c[1],f"{len(Pf)} · {int(Pf.communes.sum())}",'préfectures · unités communales recensées (116 ; 117 officielles*)',BL)
    kpi(c[2],pfmt(Pf[Pf.region=='DAGL'].pop2022.sum()/pop*100,1)+' %','de la population vit dans le Grand Lomé',RD); kpi(c[3],'× '+pfmt(Cf['pop'].max()/Cf['pop'].min(),0),'écart entre la plus grande et la plus petite commune',GO); kpi(c[4],pfmt(NAT['elec'][str(elec_year)],1)+' %',f'taux national d’accès à l’électricité ({elec_year})',GR)
    st.write(''); c=st.columns(5)
    n_ag=int(Pf.ag_total.sum()); agency_filter_label=f"{', '.join(ops) or 'aucun opérateur'} · {', '.join(sts) or 'aucun statut'}"
    kpi(c[0],str(n_ag),f'agences selon les filtres ({agency_filter_label})'); kpi(c[1],f"{int(Pf.communes_couvertes.sum())} / {int(Pf.communes.sum())}",'communes disposant d’au moins une agence sélectionnée',VI)
    kpi(c[2],pfmt(n_ag/pop*1e5,2),'agences sélectionnées pour 100 000 habitants',CY); kpi(c[3],str(int((Pf.ag_total==0).sum())),'préfectures sans agence selon filtres',RD); kpi(c[4],pfmt(Pf[Pf[elec_col]<25].pop2022.sum()/pop*100,1)+' %',f'population dans une préfecture sous 25 % ({elec_year})',GO)
    st.write(''); a,b=st.columns(2)
    med_elec=Pf[elec_col].median(); med_ag=Pf.ag_pour_100k.median()
    fig=px.scatter(Pf,x=elec_col,y='ag_pour_100k',size='pop2022',color='reg',hover_name='nom',color_discrete_map=CM,size_max=42,
        hover_data={elec_col:':.1f','ag_pour_100k':':.2f','pop2022':':,','reg':True},
        labels={elec_col:f'Accès à l’électricité {elec_year} (%)','ag_pour_100k':'Agences pour 100 000 habitants','reg':'Région'},title=f'Électricité {elec_year} × agences : 4 zones d’action')
    fig.add_vline(x=med_elec,line_dash='dash',line_color='#6B7E91',annotation_text=f'Médiane électricité : {med_elec:.1f} %',annotation_position='top')
    fig.add_hline(y=med_ag,line_dash='dash',line_color='#6B7E91',annotation_text=f'Médiane agences : {med_ag:.2f}',annotation_position='top left')
    for x,y,xa,ya,text,color in [(.01,.02,'left','bottom','PRIORITÉ DOUBLE',RD),(.01,.90,'left','top','PRIORITÉ ÉLECTRICITÉ',GO),(.99,.02,'right','bottom','PRIORITÉ AGENCES',VI),(.99,.90,'right','top','CONSOLIDER',GR)]:
        fig.add_annotation(x=x,y=y,xref='paper',yref='paper',xanchor=xa,yanchor=ya,text=f'<b>{text}</b>',showarrow=False,font=dict(size=11,color=color),bgcolor='rgba(255,255,255,.75)',opacity=.9)
    a.plotly_chart(style(fig,400),width='stretch')
    Rf=Pf.groupby('reg').agg(pop=('pop2022','sum'),ag=('ag_total','sum'),sans=('sans_elec_reference','sum')).reset_index()
    m=pd.melt(pd.DataFrame({'Région':Rf.reg,'Population':Rf['pop']/Rf['pop'].sum()*100,'Agences':Rf.ag/max(Rf.ag.sum(),1)*100,'Personnes sans électricité':Rf.sans/Rf.sans.sum()*100}),id_vars='Région',var_name='Part',value_name='%')
    m['etiquette']=m['%'].map(lambda v:pfmt(v,0)+' %')
    fig=px.bar(m,x='Région',y='%',color='Part',barmode='group',color_discrete_sequence=[BL,CY,GO],text='etiquette',title='Répartition nationale par région')
    fig.update_traces(textposition='outside',cliponaxis=False,textfont=dict(size=11))
    fig.update_yaxes(title='Part du total national (%)',range=[0,max(100,m['%'].max()*1.18)])
    b.plotly_chart(style(fig,400),width='stretch')
    correlation_data=Pf[[elec_col,'ag_pour_100k']].dropna()
    r=np.corrcoef(correlation_data[elec_col],correlation_data.ag_pour_100k)[0,1] if len(correlation_data)>2 and correlation_data.ag_pour_100k.nunique()>1 else float('nan')
    signal(f"<b>Le signal.</b> Le Grand Lomé concentre {pfmt(P[P.region=='DAGL'].pop2022.sum()/P.pop2022.sum()*100,0)} % des habitants. La corrélation entre l’accès à l’électricité {elec_year} et la densité d’agences sélectionnées est de {pfmt(r,2)} sur le périmètre courant : améliorer l’un ne règle pas nécessairement l’autre.")
    st.markdown("<div class='kick' style='margin-top:1.4rem'>Vue immersive</div>",unsafe_allow_html=True)
    st.markdown('#### Le Togo en relief : population, électricité et besoin en 3D')
    territory_3d(Pf,elec_col,elec_year)
# ------------------------------------------------------------------ 02
elif nav==PAGES[1]:
    head('Profil démographique','Qui vit où ? Des préfectures et des communes de tailles très différentes',f'Périmètre : {sel} · recensement 2022')
    with st.expander('Affiner par commune et canton (vues démographiques uniquement)'):
        commune_labels = {
            f"{row.pref_nom} · {row.nom}": (row.prefecture, row.nom)
            for row in Cf.itertuples()
        }
        commune_options = sorted(commune_labels)
        st.session_state.f_communes = [
            value for value in st.session_state.get('f_communes', [])
            if value in commune_options
        ]
        selected_communes = st.multiselect(
            'Communes', commune_options, key='f_communes',
            placeholder='Toutes les communes du périmètre',
        )
        if selected_communes:
            chosen_keys = [commune_labels[label] for label in selected_communes]
            Cf_profile = Cf[
                Cf.apply(lambda row: (row.prefecture, row.nom) in chosen_keys, axis=1)
            ].copy()
            K_options_base = Kf[
                Kf.apply(lambda row: (row.prefecture, row.commune) in chosen_keys, axis=1)
            ].copy()
        else:
            Cf_profile = Cf.copy()
            K_options_base = Kf.copy()
        canton_labels = {
            f"{row.prefecture} · {row.commune} · {row.canton}": (row.prefecture, row.commune, row.canton)
            for row in K_options_base.itertuples()
        }
        canton_options = sorted(canton_labels)
        st.session_state.f_cantons = [
            value for value in st.session_state.get('f_cantons', [])
            if value in canton_options
        ]
        selected_cantons = st.multiselect(
            'Cantons', canton_options, key='f_cantons',
            placeholder='Tous les cantons des communes sélectionnées',
        )
        if selected_cantons:
            chosen_cantons = [canton_labels[label] for label in selected_cantons]
            K_profile = K_options_base[
                K_options_base.apply(
                    lambda row: (row.prefecture, row.commune, row.canton) in chosen_cantons,
                    axis=1,
                )
            ].copy()
        else:
            K_profile = K_options_base
    scope_parts = []
    if selected_communes:
        scope_parts.append(f"{len(selected_communes)} commune(s)")
    if selected_cantons:
        scope_parts.append(f"{len(selected_cantons)} canton(s)")
    profile_scope = ' · '.join(scope_parts) if scope_parts else 'Toutes les unités du périmètre'
    st.caption(f"Sous-périmètre démographique : {profile_scope}. Les autres vues restent au niveau régional/préfectoral.")
    c=st.columns(5); kpi(c[0],pfmt(K_profile['pop'].sum()),'population des cantons sélectionnés'); kpi(c[1],pfmt(Cf_profile['pop'].median()),'taille médiane des communes affichées',BL); kpi(c[2],pfmt(Pf.sort_values('pop2022',ascending=False).head(5).pop2022.sum()/pop*100,1)+' %','part des 5 plus grandes préfectures',GO); kpi(c[3],str(len(K_profile)),'cantons affichés',VI); kpi(c[4],pfmt(K_profile['pop'].median()),'habitants par canton (médiane)',CY)
    st.caption('Le fichier source regroupe Danyi 1 et Danyi 2 en une seule unité communale : 116 lignes communales exploitables pour 117 communes officielles. Leur population ne peut pas être ventilée sans donnée source complémentaire.')
    tab_com,tab_can=st.tabs(['Communes','Cantons'])
    with tab_com:
        a,b=st.columns([3,2])
        fig=px.treemap(Pf,path=[px.Constant('Togo'),'reg','nom'],values='pop2022',color='reg',color_discrete_map=CM|{'(?)':'#223'},title='Poids relatif des préfectures (surface = population)'); fig.update_traces(textinfo='label+percent root')
        a.plotly_chart(style(fig,460,False),width='stretch')
        fig=px.histogram(Cf_profile,x='pop',nbins=25,color_discrete_sequence=[CY],labels={'pop':'Population de la commune'},title='Taille des unités communales recensées'); fig.add_vline(x=Cf_profile['pop'].median(),line_dash='dash',line_color=GO,annotation_text='médiane')
        b.plotly_chart(style(fig,460,False),width='stretch')
        max_communes=min(25,len(Cf_profile))
        if max_communes==1:
            n=1
            st.session_state.n_com=1
        else:
            st.session_state.n_com=min(max(st.session_state.get('n_com',10),1),max_communes)
            n=st.slider('Nombre de communes à afficher dans le classement',1,max_communes,key='n_com')
        a,b=st.columns(2)
        cols={'nom':'Commune','pref_nom':'Préfecture','reg':'Région','pop':'Population'}
        top=Cf_profile.nlargest(n,'pop')[list(cols)].rename(columns=cols); bot=Cf_profile.nsmallest(n,'pop')[list(cols)].rename(columns=cols)
        a.markdown('**Les plus peuplées**'); a.dataframe(top,hide_index=True,width='stretch'); b.markdown('**Les moins peuplées**'); b.dataframe(bot,hide_index=True,width='stretch')
    with tab_can:
        fig=px.histogram(K_profile,x='pop',nbins=30,color_discrete_sequence=[VI],labels={'pop':'Population du canton'},title='Distribution de la population des cantons'); fig.add_vline(x=K_profile['pop'].median(),line_dash='dash',line_color=GO,annotation_text='médiane')
        st.plotly_chart(style(fig,380,False),width='stretch')
        max_cantons=min(25,len(K_profile))
        if max_cantons==1:
            n_k=1
            st.session_state.n_can=1
        else:
            st.session_state.n_can=min(max(st.session_state.get('n_can',10),1),max_cantons)
            n_k=st.slider('Nombre de cantons dans les classements',1,max_cantons,key='n_can')
        a,b=st.columns(2)
        kcols={'canton':'Canton','commune':'Commune','prefecture':'Préfecture','pop':'Population'}
        kt=K_profile.nlargest(n_k,'pop')[list(kcols)].rename(columns=kcols); kb=K_profile.nsmallest(n_k,'pop')[list(kcols)].rename(columns=kcols)
        a.markdown('**Plus peuplés**'); a.dataframe(kt,hide_index=True,width='stretch'); b.markdown('**Moins peuplés**'); b.dataframe(kb,hide_index=True,width='stretch')
        st.caption('Chaque ligne de canton est rattachée à sa commune et les populations de cantons se réconcilient avec celles des communes dans le recensement.')
    tab=Pf[['nom','reg','pop2022','part_pop_pct','rang_pop','n_communes','n_cantons']].rename(columns={'nom':'Préfecture','reg':'Région','pop2022':'Population 2022','part_pop_pct':'Part du pays (%)','rang_pop':'Rang','n_communes':'Communes','n_cantons':'Cantons'}).sort_values('Rang')
    st.markdown('**Profil de chaque préfecture**'); st.dataframe(tab.round(1),hide_index=True,width='stretch'); csv_btn(tab,'profil_prefectures.csv','dl_prof')
    signal(f"<b>Le signal.</b> Golfe et Agoé-Nyivé regroupent {pfmt(P[P.region=='DAGL'].pop2022.sum()/P.pop2022.sum()*100,0)} % des Togolais. Cinq préfectures abritent {pfmt(P.sort_values('pop2022',ascending=False).head(5).pop2022.sum()/P.pop2022.sum()*100,0)} % de la population : les guichets de proximité ne peuvent pas être répartis à égalité par préfecture.")
# ------------------------------------------------------------------ 03
elif nav==PAGES[2]:
    head('Évolution 2010–2022','Comparer 2010 et 2022 malgré le changement de découpage','On compare des unités équivalentes : le Grand Lomé additionne Lomé et Golfe en 2010, et Golfe et Agoé-Nyivé en 2022.')
    Uf=U[U.region.isin(Pf.region)].copy(); nat_g=(U.pop2022.sum()/U.pop2010.sum()-1)*100; Uf['atypique']=(Uf.croissance_pct<10)|(Uf.croissance_pct>55)
    c=st.columns(4); kpi(c[0],pfmt(U.pop2010.sum()/1e6,2)+' M','habitants en 2010'); kpi(c[1],pfmt(U.pop2022.sum()/1e6,2)+' M','habitants en 2022',BL); kpi(c[2],'+'+pfmt(nat_g,1)+' %','croissance entre les deux recensements',GO); kpi(c[3],pfmt(((U.pop2022.sum()/U.pop2010.sum())**(1/12)-1)*100,2)+' %','croissance annuelle moyenne',GR)
    st.write(''); mode=st.radio('Mesure',['Croissance totale (%)','Croissance annuelle (%)','Habitants gagnés'],horizontal=True,key='mode_g'); col={'Croissance totale (%)':'croissance_pct','Croissance annuelle (%)':'taux_annuel_pct'}.get(mode)
    Uf['gain']=Uf.pop2022-Uf.pop2010; y=col or 'gain'; Uo=Uf.sort_values(y)
    fig=px.bar(Uo,x=y,y='unite',orientation='h',color='atypique',color_discrete_map={False:CY,True:GO},hover_data={'pop2010':':,','pop2022':':,','prefectures_2022':True,'atypique':False},labels={'unite':'','atypique':'Évolution atypique'},title='Évolution par unité comparable')
    if col=='croissance_pct': fig.add_vline(x=nat_g,line_dash='dash',line_color=RD,annotation_text='moyenne nationale')
    st.plotly_chart(style(fig,max(420,len(Uo)*20)),width='stretch')
    warn('Les unités en jaune ont une croissance inférieure à 10 % ou supérieure à 55 % entre 2010 et 2022, très éloignée de la moyenne. Cela peut signaler un changement de limites ou une différence de collecte, pas seulement une dynamique démographique : à vérifier avant toute décision.')
    st.markdown('#### Projection tendancielle')
    a,b=st.columns([1,2]); h=a.slider('Année cible',2023,2040,2030,key='proj_year'); sc=a.radio('Hypothèse',['Rythme propre à chaque unité','Rythme national uniforme'],key='proj_sc')
    g=Uf.taux_annuel_pct/100 if sc.startswith('Rythme propre') else pd.Series(((U.pop2022.sum()/U.pop2010.sum())**(1/12)-1),index=Uf.index)
    Uf['proj']=Uf.pop2022*(1+g)**(h-2022); pr=Uf.groupby('region').agg(a=('pop2022','sum'),p=('proj','sum')).reset_index(); pr['reg']=pr.region.map(rname)
    fig=go.Figure([go.Bar(x=pr.reg,y=pr.a,name='2022',marker_color=BL),go.Bar(x=pr.reg,y=pr.p,name=str(h),marker_color=CY)]); fig.update_layout(barmode='group',title=f'Population projetée en {h}')
    b.plotly_chart(style(fig,330),width='stretch'); st.caption(f"Total projeté en {h} : {pfmt(Uf.proj.sum()/1e6,2)} M d’habitants (scénario tendanciel, sans effet de politique publique).")
    with st.expander('Table de correspondance entre les deux découpages'):
        t=Uf[['unite','region','prefectures_2022','pop2010','pop2022','croissance_pct','taux_annuel_pct']].rename(columns={'unite':'Unité comparable','region':'Région','prefectures_2022':'Préfectures 2022','pop2010':'Population 2010','pop2022':'Population 2022','croissance_pct':'Croissance (%)','taux_annuel_pct':'Taux annuel (%)'}); st.dataframe(t.round(2),hide_index=True,width='stretch'); csv_btn(t,'correspondance_2010_2022.csv','dl_cw')
    signal("<b>Le signal.</b> Entre 2010 et 2022 la population a augmenté de près d’un tiers. Plusieurs préfectures voient leur population presque stagner ou doubler selon les sources : la qualité du découpage compte autant que la démographie.")
# ------------------------------------------------------------------ 04
elif nav==PAGES[3]:
    head('Accès aux services de base','Électricité et agences CEET / TdE : où l’accès manque',f'Périmètre : {sel}')
    t1,t2,t3,t4=st.tabs(['Électricité','Agences CEET et TdE','Mesurer les inégalités','Carte préfectorale'])
    with t1:
        known_electricity=Pf.dropna(subset=[elec_col])
        lo=known_electricity.loc[known_electricity[elec_col].idxmin()] if not known_electricity.empty else None
        hi=known_electricity.loc[known_electricity[elec_col].idxmax()] if not known_electricity.empty else None
        estimated_without_electricity=Pf.sans_elec_reference.sum(min_count=1)
        c=st.columns(4)
        kpi(c[0],pfmt(NAT['elec'][str(elec_year)],1)+' %',f'taux national {elec_year} (publié)')
        kpi(c[1],pfmt(lo[elec_col],1)+' %' if lo is not None else 'n.d.',f'le plus bas : {lo.nom}' if lo is not None else 'aucun taux disponible',RD)
        kpi(c[2],pfmt(hi[elec_col],1)+' %' if hi is not None else 'n.d.',f'le plus haut : {hi.nom}' if hi is not None else 'aucun taux disponible',GR)
        kpi(c[3],pfmt(estimated_without_electricity/1e6,2)+' M' if pd.notna(estimated_without_electricity) else 'n.d.',f'sans accès estimés au taux {elec_year} appliqué à la population 2022',GO)
        missing_electricity=Pf[elec_col].isna()
        if missing_electricity.any():
            warn(f"Taux électrique {elec_year} indisponible pour {', '.join(Pf.loc[missing_electricity,'nom'])}. Ces territoires sont exclus des classements et scores qui nécessitent ce taux.")
        if known_electricity.empty:
            st.info(f"Aucun taux préfectoral {elec_year} n’est disponible dans le périmètre sélectionné.")
        a,b=st.columns(2); mes=a.radio('Mesure',[f'Taux d’accès {elec_year} (%)','Personnes sans accès'],horizontal=True,key='el_mes'); nn=b.slider('Nombre de préfectures affichées',5,39,15,key='el_n')
        col,asc=(elec_col,True) if mes.startswith('Taux') else ('sans_elec_reference',False); d=Pf.sort_values(col,ascending=asc).head(nn)
        fig=px.bar(d,x=col,y='nom',orientation='h',color='reg',color_discrete_map=CM,labels={col:mes,'nom':'','reg':'Région'},title='Classement des préfectures'); fig.update_yaxes(autorange='reversed'); st.plotly_chart(style(fig,max(360,nn*24)),width='stretch')
        sel_p=st.multiselect('Comparer l’évolution 2018–2021',sorted(Pf.nom),default=list(Pf.sort_values(elec_col).nom.head(3))+list(Pf.sort_values(elec_col).nom.tail(1)),key='el_cmp')
        if sel_p:
            d=Pf[Pf.nom.isin(sel_p)].melt(id_vars='nom',value_vars=[f'elec_{y}' for y in range(2018,2022)],var_name='Année',value_name='Taux'); d['Année']=d.Année.str[-4:]
            fig=px.line(d,x='Année',y='Taux',color='nom',markers=True,labels={'Taux':'Accès (%)','nom':''},title='Progression du taux d’accès'); st.plotly_chart(style(fig,360),width='stretch')
        pj_columns=['nom','reg','elec_2018']
        if elec_year!=2018: pj_columns.append(elec_col)
        pj_columns.extend(['elec_pente_pt_an','elec_annee_95'])
        pj=Pf[pj_columns].copy(); pj['Année 95 %']=pj.elec_annee_95.map(lambda x:'jamais au rythme actuel' if pd.isna(x) else ('déjà atteint' if x<=2021 else (str(int(round(x))) if x<2100 else 'après 2100')))
        pj=pj.rename(columns={'nom':'Préfecture','reg':'Région','elec_2018':'2018 (%)',elec_col:f'{elec_year} (%)','elec_pente_pt_an':'Gain (points/an)'}).drop(columns='elec_annee_95').sort_values(f'{elec_year} (%)')
        st.caption('La projection vers 95 % est calculée à partir de la tendance 2018–2021, quel que soit le millésime sélectionné.')
        st.markdown('**À quelle année chaque préfecture atteindrait 95 % au rythme observé 2018–2021 ?**'); st.dataframe(pj.round(1),hide_index=True,width='stretch'); csv_btn(pj,'projection_electricite.csv','dl_el')
        warn('Deux taux publiés dépassent 100 %, ce qui est impossible : Zio en 2021 (106,8 %) et Agoé-Nyivé en 2019 (106,5 %). Ils sont plafonnés à 100 % dans tous les calculs. Pour Zio, la population 2022 a aussi augmenté de 68 % depuis 2010 : un problème de population de référence est probable.')
        warn('Taux publiés par groupe de préfectures : Lacs et Bas-Mono, Ogou et Anié, Haho et Moyen-Mono, Sotouboua et Mô, Kpendjal et Kpendjal-Ouest, Oti et Oti-Sud partagent le même taux. La projection est tendancielle sur seulement 4 points : elle indique un ordre de grandeur, pas une prévision.')
    with t2:
        a,b=st.columns([3,2])
        if Af.empty: a.info('Aucune agence ne correspond aux filtres.')
        else:
            fig=px.scatter_map(Af,lat='lat',lon='lon',color='operateur',hover_name='etab_nom',hover_data={'nom_pref':True,'statut':True,'lat':False,'lon':False},color_discrete_map={'TdE':CY,'CEET':GO},labels={'operateur':'Opérateur','nom_pref':'Préfecture','statut':'Statut'},zoom=5.6,center={'lat':8.4,'lon':1.0},map_style='carto-positron',title='Localisation des agences (bleu : eau · TdE, ambre : électricité · CEET)')
            fig.update_traces(marker=dict(size=11,opacity=.9))
            fig.update_layout(height=520,margin=dict(l=0,r=0,t=40,b=0),paper_bgcolor='rgba(0,0,0,0)',font=dict(color='#10243D'),title=dict(font=dict(color='#10243D',size=15)),hoverlabel=dict(bgcolor='#10243D',font=dict(color='#FFFFFF')),legend=dict(orientation='h',y=-0.05)); a.plotly_chart(fig,width='stretch')
        d=Pf.sort_values('ag_pour_100k'); fig=px.bar(d.head(20),x='ag_pour_100k',y='nom',orientation='h',color='reg',color_discrete_map=CM,labels={'ag_pour_100k':'Agences pour 100 000 hab.','nom':'','reg':'Région'},title='Les 20 préfectures les moins desservies'); fig.update_yaxes(autorange='reversed'); b.plotly_chart(style(fig,520,False),width='stretch')
        c=st.columns(4); kpi(c[0],str(int(Pf.ag_total.sum())),'agences (en service ou non renseignées)'); kpi(c[1],f"{int(Pf.communes_couvertes.sum())} / {int(Pf.communes.sum())}",'communes couvertes',VI); kpi(c[2],str(int(Pf.communes_2op.sum())),'communes avec les deux opérateurs',GR); kpi(c[3],str(int((Pf.ag_CEET==0).sum())),'préfectures sans agence CEET',RD)
        st.write(''); tb=Pf[['nom','reg','pop2022','ag_TdE','ag_CEET','ag_total','ag_pour_100k','hab_par_agence','communes','communes_couvertes']].rename(columns={'nom':'Préfecture','reg':'Région','pop2022':'Population','ag_TdE':'Agences TdE','ag_CEET':'Agences CEET','ag_total':'Total','ag_pour_100k':'Pour 100 000 hab.','hab_par_agence':'Habitants par agence','communes':'Communes','communes_couvertes':'Communes couvertes'}).sort_values('Pour 100 000 hab.')
        st.dataframe(tb.round(2),hide_index=True,width='stretch'); csv_btn(tb,'agences_par_prefecture.csv','dl_ag')
    with t3:
        g1=weighted_gini(Pf.pop2022,Pf.ag_total)
        people_with_access=Pf.pop2022*Pf[elec_col]/100
        g2=weighted_gini(Pf.pop2022,people_with_access)
        valid_electricity=int(Pf[elec_col].notna().sum())
        c=st.columns(3)
        kpi(c[0],pfmt(g1,2) if np.isfinite(g1) else 'n.d.','Gini agences (0 = égalité) · périmètre filtré',CY)
        kpi(c[1],pfmt(g2,2) if np.isfinite(g2) else 'n.d.',f'Gini accès électrique {elec_year} · périmètre filtré',GO)
        kpi(c[2],'× '+pfmt(Pf[elec_col].max()/Pf[elec_col].min(),0),f'écart entre préfectures extrêmes ({elec_year})',RD)
        agency_pop,agency_share=weighted_lorenz(Pf.pop2022,Pf.ag_total)
        electricity_pop,electricity_share=weighted_lorenz(Pf.pop2022,people_with_access)
        a,b=st.columns(2)
        agency_trace=go.Scatter(x=agency_pop,y=agency_share,name='Agences',line=dict(color=CY,width=3),fill='tonexty',fillcolor='rgba(0,127,155,.16)') if np.isfinite(g1) else go.Scatter(x=[0,1],y=[0,0],name='Aucune agence dans la sélection',line=dict(color=CY,width=3))
        f=go.Figure([go.Scatter(x=[0,1],y=[0,1],line=dict(dash='dash',color='#6B7E91'),name='Égalité parfaite'),agency_trace]); f.update_layout(title='Lorenz agences (sélection appliquée)',xaxis_title='Part cumulée de la population',yaxis_title='Part cumulée des agences'); a.plotly_chart(style(f,380),width='stretch')
        f=go.Figure([go.Scatter(x=[0,1],y=[0,1],line=dict(dash='dash',color='#6B7E91'),name='Égalité parfaite'),go.Scatter(x=electricity_pop,y=electricity_share,name='Électricité',line=dict(color=GO,width=3),fill='tonexty',fillcolor='rgba(184,117,0,.16)')]); f.update_layout(title=f'Lorenz accès électrique {elec_year}',xaxis_title='Part cumulée de la population',yaxis_title='Part cumulée des personnes avec accès'); b.plotly_chart(style(f,380),width='stretch')
        if valid_electricity < len(Pf):
            st.caption(f"Gini électrique calculé sur les {valid_electricity} préfectures disposant d’un taux {elec_year}.")
        if np.isfinite(g1) and np.isfinite(g2):
            signal(f"<b>Le signal.</b> Plus la courbe s’écarte de la diagonale, plus l’accès est concentré. Le Gini des agences est de {pfmt(g1,2)} et celui de l’électricité de {pfmt(g2,2)} sur la sélection courante.")
        else:
            warn('Le Gini des agences ne peut pas être calculé sans agence dans la sélection. Modifiez les opérateurs, les statuts ou le périmètre.')
    with t4:
        metric_labels={
            'Population en 2022':'pop2022',
            f'Accès à l’électricité ({elec_year})':'elec_'+str(elec_year),
            'Agences pour 100 000 habitants':'ag_pour_100k',
            'Communes couvertes (%)':'couverture_communes_pct',
        }
        metric_scales={'pop2022':THEME_SCALES['population'],'elec_'+str(elec_year):THEME_SCALES['electricite'],'ag_pour_100k':THEME_SCALES['agences'],'couverture_communes_pct':THEME_SCALES['couverture']}
        metric=st.selectbox('Indicateur cartographié',list(metric_labels),key='map_metric')
        value_column=metric_labels[metric]
        map_data=Pf.dropna(subset=[value_column]).copy()
        st.caption('Survolez une préfecture pour consulter ses valeurs. Les filtres de région, préfecture, opérateur et statut s’appliquent à la carte.')
        if map_data.empty:
            st.info('Aucune valeur disponible pour cet indicateur dans le périmètre sélectionné.')
        else:
            if map_data[value_column].isna().any() or len(map_data)<len(Pf):
                warn('Les préfectures sans observation sont laissées sans couleur et exclues de la légende.')
            fig=prefecture_choropleth(
                map_data,
                value_column,
                f'{metric} · frontières préfectorales',
                metric,
                {'reg':True,'pop2022':':,.0f','elec_'+str(elec_year):':.1f','ag_pour_100k':':.2f','couverture_communes_pct':':.1f'},
                colorscale=metric_scales[value_column],
            )
            st.plotly_chart(fig,width='stretch')
        st.caption('Contours : OCHA/HDX, millésime administratif 2020. Pour harmoniser le périmètre du recensement 2022, « Lomé Commune » est rattachée à Golfe et « Plaine du Mô » à Mô. Les contours sont indicatifs, non certifiés comme limites légales 2022. Fond cartographique Carto / OpenStreetMap.')
# ------------------------------------------------------------------ 05
elif nav==PAGES[4]:
    head('État civil et pièces d’identité','Naissances enregistrées et production de documents d’identité','Séries nationales : aucune ventilation par territoire n’existe dans les données ouvertes.')
    y0,y1=yrs; t1,t2,t3=st.tabs(['État civil 2014–2019','Documents d’identité 2014–2022','Repère territorial modélisé'])
    with t1:
        ind=sorted(E.indicateur.unique()); lab={i:(i[:92]+('…' if len(i)>92 else '')) for i in ind}
        dflt=[i for i in ind if 'dans les délais de 45 jours' in i and 'non retirés' not in i]+[i for i in ind if i.startswith('Nombre de jugements supplétifs')][:1]
        ch=st.multiselect('Indicateurs à comparer',ind,default=dflt,format_func=lambda x:lab[x],key='ec_ind'); sx=st.radio('Détail',['Total','Par sexe'],horizontal=True,key='ec_sx')
        d=E[E.indicateur.isin(ch)&E.Date.between(y0,y1)&E.Value.notna()]; d=d[d.sexe=='Total'] if sx=='Total' else d[d.sexe.isin(['Homme','Femme'])]
        if d.empty: st.info('Sélectionnez au moins un indicateur.')
        else:
            d=d.assign(serie_lbl=d.indicateur.map(lambda x:lab[x][:60])+np.where(d.serie_double,' (série '+d.serie.astype(str)+')',''))
            fig=px.line(d,x='Date',y='Value',color='serie_lbl',line_dash='sexe' if sx!='Total' else None,markers=True,labels={'Value':'Nombre','Date':'','serie_lbl':''},title='Évolution des indicateurs choisis')
            an=d[d.anomalie]
            if len(an): fig.add_trace(go.Scatter(x=an.Date,y=an.Value,mode='markers',marker=dict(symbol='x',size=14,color=RD),name='Valeur aberrante',hovertext=an.indicateur.map(lambda x:lab[x][:50])))
            fig.update_xaxes(dtick=1); st.plotly_chart(style(fig,430),width='stretch')
        warn('Les croix rouges signalent des valeurs incohérentes avec le reste de la série (zéro isolé, valeur dix fois trop faible ou trop forte), par exemple 438 210 mort-nés hors formations sanitaires en 2015 ou 0 naissance enregistrée en 2016, 2018 et 2019. Elles sont conservées dans les tableaux mais exclues des conclusions. Le libellé « enfants scolarisés ne disposant pas d’acte de naissance » apparaît deux fois avec des ordres de grandeur différents (environ 360 000 puis environ 2 500) : la seconde série est à clarifier auprès de la source.')
        e=E[(E.sexe=='Total')&E.indicateur.str.contains('dans les délais de 45 jours')&~E.indicateur.str.contains('non retirés')].set_index('Date').Value
        if {2015,2019}<=set(e.index): signal(f"<b>Le signal.</b> Les enfants enregistrés dans les délais de 45 jours passent de {pfmt(e[2015])} en 2015 à {pfmt(e[2019])} en 2019, soit {pfmt((e[2019]/e[2015]-1)*100,0)} %. Sans ventilation territoriale, on ne peut pas dire où l’état civil recule : c’est la première donnée à collecter par préfecture.")
    with t2:
        d=I[I.Date.between(y0,y1)]; c=st.columns(3); v=I.set_index('Date'); CNI='Cartes Nationales d’identité'
        kpi(c[0],pfmt(v.loc[2022,CNI])+' CNI','produites en 2022 (pic 2019 : '+pfmt(v.loc[2019,CNI])+')',CY); kpi(c[1],pfmt(v.loc[2022,'Passeports']),'passeports produits en 2022',GO); kpi(c[2],'+'+pfmt((v.loc[2022,'Passeports']/v.loc[2014,'Passeports']-1)*100,0)+' %','passeports 2014 → 2022',GR)
        st.write(''); mes=st.radio('Mesure',['Nombre de documents','Pour 1 000 habitants'],horizontal=True,key='id_mes'); a,b=st.columns(2)
        if mes.startswith('Nombre'):
            f=go.Figure([go.Bar(x=d.Date,y=d[CNI],name='Cartes nationales d’identité',marker_color=CY),go.Bar(x=d.Date,y=d['Passeports'],name='Passeports',marker_color=GO),go.Bar(x=d.Date,y=d['Cartes professionnelles'],name='Cartes professionnelles',marker_color=VI)]); f.update_layout(barmode='stack',title='Documents produits par an')
        else:
            f=go.Figure([go.Scatter(x=d.Date,y=d.CNI_pour_1000,name='CNI pour 1 000 hab.',mode='lines+markers',line=dict(color=CY,width=3)),go.Scatter(x=d.Date,y=d.Passeports_pour_1000,name='Passeports pour 1 000 hab.',mode='lines+markers',line=dict(color=GO,width=3))]); f.update_layout(title='Intensité de production (population interpolée entre 2010 et 2022)')
        f.update_xaxes(dtick=1); a.plotly_chart(style(f,400),width='stretch')
        cni=I.dropna(subset=[CNI]); f=px.line(cni,x='Date',y=CNI,markers=True,title='Cartes nationales d’identité : le recul depuis 2019',color_discrete_sequence=[RD],labels={CNI:'CNI produites','Date':''}); f.update_xaxes(dtick=1); b.plotly_chart(style(f,400,False),width='stretch')
        warn('Les CNI et cartes professionnelles de 2021 ne sont pas publiées : la courbe passe de 2020 à 2022 sans point intermédiaire. La population annuelle est interpolée de façon exponentielle entre les recensements de 2010 et 2022 (hypothèse).')
        signal(f"<b>Le signal.</b> La production de CNI recule de {pfmt((1-v.loc[2022,CNI]/v.loc[2019,CNI])*100,0)} % entre 2019 et 2022 alors que celle de passeports progresse. Cette baisse est cohérente avec une offre de guichets insuffisante, mais les données ne permettent pas de le démontrer.")
    with t3:
        st.markdown('#### Ventilation indicative d’une série nationale')
        warn('Aucune donnée d’état civil ou de délivrance de pièces n’est ventilée par territoire. Cette carte répartit le total national au prorata de la population préfectorale 2022 : elle ne représente ni des volumes observés localement, ni un taux d’accès, ni un classement de performance.')
        birth_indicators=E.loc[
            E.indicateur.astype(str).str.contains('45 jours',case=False,na=False)
            & E.indicateur.astype(str).str.contains('enfants',case=False,na=False),
            'indicateur',
        ].drop_duplicates().tolist()
        cni_column=next(column for column in I.columns if column.startswith('Cartes Nationales'))
        series_options={}
        if birth_indicators:
            series_options['Naissances enregistrées dans les 45 jours']=('civil',birth_indicators[0])
        series_options.update({
            'Cartes nationales d’identité':('identite',cni_column),
            'Passeports':('identite','Passeports'),
        })
        selected_series=st.selectbox('Série nationale à répartir (estimation)',list(series_options),key='territorial_series')
        series_kind,series_column=series_options[selected_series]
        if series_kind=='civil':
            series_data=E[
                E.indicateur.eq(series_column)
                & E.sexe.eq('Total')
                & ~E.anomalie
                & E.Date.between(y0,y1)
            ][['Date','Value']].dropna()
        else:
            series_data=I.loc[I.Date.between(y0,y1),['Date',series_column]].rename(columns={series_column:'Value'}).dropna()
        available_years=sorted(series_data.Date.unique().tolist())
        if not available_years:
            st.info('Aucune valeur exploitable pour cette série dans la période sélectionnée. Ajustez le filtre de période.')
        else:
            selected_year=st.selectbox('Année observée',available_years,index=len(available_years)-1,key='territorial_year')
            observation=series_data.loc[series_data.Date.eq(selected_year),'Value']
            if len(observation)!=1:
                st.error('La série nationale contient plusieurs valeurs pour cette année ; aucune allocation ambiguë n’est affichée.')
            else:
                national_total=float(observation.iloc[0])
                allocation=allocate_national_total_by_population(national_total,P)
                territory=allocation.merge(P[['prefecture','nom','reg','pop2022']],on='prefecture',validate='one_to_one')
                selected_territories=territory[territory.prefecture.isin(Pf.prefecture)].copy()
                k=st.columns(3)
                kpi(k[0],pfmt(national_total),'total national observé · '+str(int(selected_year)),CY)
                kpi(k[1],pfmt(selected_territories.volume_modele.sum()),'volume réparti sur le périmètre sélectionné',GO)
                kpi(k[2],pfmt(selected_territories.part_population_pct.sum(),1)+' %','part de la population nationale dans le périmètre',VI)
                fig=prefecture_choropleth(
                    selected_territories,
                    'volume_modele',
                    f'{selected_series} · répartition indicative en {int(selected_year)}',
                    'Volume modélisé',
                    {'reg':True,'pop2022':':,.0f','part_population_pct':':.2f','volume_modele':':,.0f'},
                    colorscale=THEME_SCALES['modele'],
                )
                st.plotly_chart(fig,width='stretch')
                table=selected_territories[['nom','reg','pop2022','part_population_pct','volume_modele']].rename(columns={
                    'nom':'Préfecture','reg':'Région','pop2022':'Population 2022',
                    'part_population_pct':'Part de la population (%)','volume_modele':'Volume réparti (estimation)',
                }).sort_values('Volume réparti (estimation)',ascending=False)
                st.dataframe(table.round(2),hide_index=True,width='stretch')
                csv_btn(table,'repartition_indicative_etat_civil_identite.csv','dl_territorial_series')
                st.caption('Hypothèse : volume estimé = total national observé × part de la préfecture dans la population 2022. Les résultats totalisent le chiffre national avant application des filtres. Aucun chiffre local n’est observé.')
# ------------------------------------------------------------------ 06
elif nav==PAGES[5]:
    head('Priorités et simulateur','Où renforcer les services publics en premier ?',f'Périmètre : {sel}')
    t1,t2,t3=st.tabs(['Indice de besoin','Simulateur d’agences','Recommandations'])
    with t1:
        a,b,c=st.columns(3); we=a.slider('Poids électricité',0,100,40,key='w_e'); wa=b.slider('Poids densité d’agences',0,100,30,key='w_a'); wc=c.slider('Poids couverture des communes',0,100,30,key='w_c')
        d=Pf.copy()
        score_components=need_score_components(d,elec_col)
        d[['score_elec','score_agences','score_couverture']]=score_components
        s=we+wa+wc or 1
        d['indice']=(d.score_elec*we+d.score_agences*wa+d.score_couverture*wc)/s
        d['besoin']=100-d.indice
        robust_weights=np.random.default_rng(42).dirichlet([1,1,1],5000)
        components=d[['score_elec','score_agences','score_couverture']].to_numpy()
        robust_need=100-components@robust_weights.T
        robust_rank=np.argsort(np.argsort(-robust_need,axis=0),axis=0)
        d['premier_pct']=(robust_rank==0).mean(axis=1)*100
        d['top5_pct']=(robust_rank<min(5,len(d))).mean(axis=1)*100
        d=d.sort_values('besoin',ascending=False); nn=st.slider('Nombre de préfectures affichées',5,39,12,key='n_pri')
        f=px.bar(d.head(nn),x='besoin',y='nom',orientation='h',color='reg',color_discrete_map=CM,labels={'besoin':'Indice de besoin (0–100)','nom':'','reg':'Région'},title='Préfectures où le besoin est le plus fort'); f.update_yaxes(autorange='reversed'); st.plotly_chart(style(f,max(340,nn*26)),width='stretch')
        robust=d.nlargest(10,'top5_pct').sort_values('top5_pct'); f=px.bar(robust,x='top5_pct',y='nom',orientation='h',color='reg',color_discrete_map=CM,text='top5_pct',labels={'top5_pct':'Présente dans le top 5 (%)','nom':'','reg':'Région'},title='Robustesse du diagnostic : top 5 sous 5 000 pondérations')
        f.update_traces(texttemplate='%{text:.0f} %',textposition='outside',cliponaxis=False); f.update_xaxes(range=[0,max(100,robust.top5_pct.max()*1.18)]); st.plotly_chart(style(f,max(340,len(robust)*26)),width='stretch')
        t=d[['nom','reg','pop2022',elec_col,'ag_pour_100k','couverture_communes_pct','besoin','premier_pct','top5_pct']].rename(columns={'nom':'Préfecture','reg':'Région','pop2022':'Population',elec_col:f'Électricité {elec_year} (%)','ag_pour_100k':'Agences / 100 000','couverture_communes_pct':'Communes couvertes (%)','besoin':'Indice de besoin','premier_pct':'1re (% des tirages)','top5_pct':'Top 5 (% des tirages)'})
        st.dataframe(t.round(1),hide_index=True,width='stretch'); csv_btn(t,'indice_besoin.csv','dl_idx')
        st.caption('Les deux dernières colonnes mesurent la robustesse : part de 5 000 pondérations aléatoires pour lesquelles la préfecture est 1re ou dans les 5 premières. Elles ne dépendent pas des curseurs.')
    with t2:
        tgt=st.slider('Objectif : agences pour 100 000 habitants',0.5,5.0,1.5,0.1,key='tgt'); d=Pf.copy(); d['necessaire']=np.ceil(tgt*d.pop2022/1e5); d['a_creer']=(d.necessaire-d.ag_total).clip(lower=0).astype(int)
        c=st.columns(3); kpi(c[0],str(int(d.a_creer.sum())),'agences à créer pour atteindre l’objectif'); kpi(c[1],f"{int((d.ag_pour_100k<tgt).sum())} / {len(d)}",'préfectures sous l’objectif',RD); kpi(c[2],str(int(d.ag_total.sum())),'agences existantes (CEET et TdE)',GO)
        st.write(''); dd=d[d.a_creer>0].sort_values('a_creer',ascending=False).head(20)
        if dd.empty: st.success('Toutes les préfectures atteignent déjà cet objectif.')
        else:
            f=px.bar(dd,x='a_creer',y='nom',orientation='h',color='reg',color_discrete_map=CM,labels={'a_creer':'Agences à créer','nom':'','reg':'Région'},title='Où créer des agences (20 premières préfectures)'); f.update_yaxes(autorange='reversed'); st.plotly_chart(style(f,max(340,len(dd)*24)),width='stretch')
        t=d[['nom','reg','pop2022','ag_total','ag_pour_100k','necessaire','a_creer']].rename(columns={'nom':'Préfecture','reg':'Région','pop2022':'Population','ag_total':'Agences','ag_pour_100k':'Pour 100 000','necessaire':'Agences nécessaires','a_creer':'À créer'}).sort_values('À créer',ascending=False); st.dataframe(t.round(2),hide_index=True,width='stretch'); csv_btn(t,'simulation_agences.csv','dl_sim')
        st.caption('Une « agence » désigne indifféremment une agence CEET ou TdE. Le simulateur indique un ordre de grandeur et ne tient pas compte de la distance ni de la taille des agences.')
    with t3:
        ze=Pf[Pf[elec_col]<10]; za=Pf[Pf.ag_total==0]; cm=int(Pf.communes.sum()-Pf.communes_couvertes.sum())
        recs=[        ('1',f"Électrifier en priorité les préfectures à moins de 10 % ({elec_year})",f"{len(ze)} préfectures, {pfmt(ze.pop2022.sum())} habitants : {', '.join(ze.sort_values(elec_col).nom.head(5))}",f"Taux d’accès {elec_year} par préfecture"),
         ('2','Ouvrir une première agence dans chaque préfecture sans agence',f"{len(za)} préfectures : {', '.join(za.nom)}",'Nombre de préfectures sans agence : de '+str(len(za))+' à 0'),
         ('3','Couvrir les communes sans guichet par des agences mobiles ou des points relais',f"{cm} communes sur {int(P.communes.sum())} n’ont aucune agence CEET ou TdE",'Communes couvertes : de '+str(int(P.communes_couvertes.sum()))+' à augmenter'),
         ('4','Mutualiser les guichets CEET et TdE là où un seul opérateur est présent',f"Seules {int(P.communes_2op.sum())} communes ont les deux opérateurs",'Communes avec deux opérateurs ou guichet commun'),
         ('5','Ventiler l’état civil et la production de CNI par préfecture et publier chaque année','Les données actuelles sont nationales et contiennent plusieurs valeurs aberrantes','Séries territoriales complètes, sans valeur aberrante')]
        for n,t,pf,sv in recs: st.markdown(f"<div class='sig'><b>{n}. {t}</b><br><span style='color:#5C7088'>{pf}</span><br><span style='color:#8A5A00;font-size:.85rem;font-weight:600'>Indicateur de suivi : {sv}</span></div>",unsafe_allow_html=True)
        warn('Ces recommandations découlent d’écarts mesurés dans les données ouvertes. Elles ne démontrent pas de lien causal entre accès aux services et bien-être, et leurs cibles sont à valider avec les autorités.')
# ------------------------------------------------------------------ 07
elif nav==PAGES[6]:
    head('Fiche territoire','Le profil complet d’une préfecture','Choisissez un territoire : ses indicateurs sont comparés à la moyenne nationale et à sa région.')
    names=sorted(Pf.nom); default_name='Kozah' if 'Kozah' in names else names[0]
    if st.session_state.get('fiche') not in names: st.session_state.fiche=default_name
    name=st.selectbox('Préfecture',names,key='fiche'); r=Pf[Pf.nom==name].iloc[0]; reg_df=Pf[Pf.region==r.region]
    c=st.columns(5); kpi(c[0],pfmt(r.pop2022),f"habitants · {pfmt(r.part_pop_pct,1)} % du pays · rang {int(r.rang_pop)}/39"); kpi(c[1],f"{int(r.n_communes)} · {int(r.n_cantons)}",'communes · cantons',BL); kpi(c[2],pfmt(r[elec_col],1)+' %',f"électricité {elec_year} (national {pfmt(NAT['elec'][str(elec_year)],1)} %)",GR)
    kpi(c[3],str(int(r.ag_total)),f"agences ({pfmt(r.ag_pour_100k,2)} pour 100 000 hab.)",GO); kpi(c[4],f"{int(r.communes_couvertes)}/{int(r.communes)}",'communes avec agence',VI)
    st.write(''); a,b=st.columns(2)
    cats=['Accès électricité','Agences / hab.','Couverture communes','Population']; pct=lambda s,v:(s<=v).mean()*100
    vals=[pct(Pf[elec_col],r[elec_col]) if pd.notna(r[elec_col]) else np.nan,pct(Pf.ag_pour_100k,r.ag_pour_100k),pct(Pf.couverture_communes_pct,r.couverture_communes_pct),pct(Pf.pop2022,r.pop2022)]
    f=go.Figure([go.Scatterpolar(r=vals+[vals[0]],theta=cats+[cats[0]],fill='toself',name=name,line=dict(color=CY)),go.Scatterpolar(r=[50]*5,theta=cats+[cats[0]],name='Médiane nationale',line=dict(color='#6F86A8',dash='dash'))]); f.update_layout(polar=dict(radialaxis=dict(range=[0,100],gridcolor='#C9D6E2',linecolor='#B7C8D6'),angularaxis=dict(gridcolor='#C9D6E2',linecolor='#B7C8D6'),bgcolor='rgba(255,255,255,.55)'),title='Position parmi les 39 préfectures (percentile)'); a.plotly_chart(style(f,380),width='stretch')
    xs=list(range(2018,elec_year+1)); y=[f'elec_{year}' for year in xs]; f=go.Figure([go.Scatter(x=xs,y=r[y].values.astype(float),name=name,line=dict(color=CY,width=3),mode='lines+markers'),go.Scatter(x=xs,y=reg_df[y].mean().values,name='Moyenne régionale filtrée',line=dict(color=GO,dash='dash')),go.Scatter(x=xs,y=[NAT['elec'][str(year)] for year in xs],name='National',line=dict(color='#6F86A8',dash='dot'))]); f.update_layout(title=f'Accès à l’électricité 2018–{elec_year} (%)'); f.update_xaxes(dtick=1); b.plotly_chart(style(f,380),width='stretch')
    a,b=st.columns(2); cc=C[C.prefecture==r.prefecture][['nom','pop']].rename(columns={'nom':'Commune','pop':'Population'}); a.markdown('**Communes**'); a.dataframe(cc,hide_index=True,width='stretch')
    ga=Af[Af.nom_pref==name][['etab_nom','operateur','commune_nom_bdd','statut']].rename(columns={'etab_nom':'Agence','operateur':'Opérateur','commune_nom_bdd':'Commune','statut':'Statut'}); b.markdown('**Agences (filtres appliqués)**')
    if ga.empty: b.info('Aucune agence CEET ou TdE recensée dans cette préfecture.')
    else: b.dataframe(ga,hide_index=True,width='stretch')
    current_weights=(st.session_state.get('w_e',40),st.session_state.get('w_a',30),st.session_state.get('w_c',30))
    fiche_needs=calculate_need_index(Pf,elec_col,current_weights)
    fiche_ranks=pd.Series(fiche_needs,index=Pf.index).rank(ascending=False,method='min')
    rank=fiche_ranks.loc[r.name]
    rank_text=f"rang {int(rank)} dans les préfectures sélectionnées" if pd.notna(rank) else "rang non calculable (taux électrique indisponible)"
    elec_text=pfmt(r[elec_col],1)+' %' if pd.notna(r[elec_col]) else 'donnée indisponible'
    signal(f"<b>Lecture.</b> {name} ({rname(r.region)}) compte {pfmt(r.pop2022)} habitants, avec un accès à l’électricité de {elec_text} en {elec_year} et {pfmt(r.ag_pour_100k,2)} agence(s) pour 100 000 habitants après filtres. Son indice de besoin la place au {rank_text} (1 = besoin le plus fort).")
    if r.elec_partage: warn('Le taux d’électricité de cette préfecture est partagé avec une ou plusieurs préfectures voisines (groupe : '+r.groupe_elec.title()+').')
    csv_btn(pd.DataFrame([r.drop(['nom','reg'])]),f'fiche_{name}.csv','dl_fiche')
# ------------------------------------------------------------------ 08
else:
    head('Méthode et qualité des données','Comment les chiffres sont construits, et ce qu’il faut en penser')
    st.markdown("""**Découpage 2022.** La liste à plat du recensement 2022 est reconstruite en hiérarchie région → préfecture → commune → canton. Contrôles réussis : somme des communes = préfecture, somme des préfectures = région, somme des régions = 8 095 498 habitants. Le plus grand écart entre communes (35,4) retrouve le chiffre de l’énoncé.

**Découpage 2010.** Le recensement 2010 compte 36 préfectures et la commune de Lomé ; la somme reproduit exactement les 6 191 155 habitants. Pour comparer, trois regroupements sont faits : *Grand Lomé* (Lomé et Golfe en 2010 ; Golfe et Agoé-Nyivé en 2022), *Kpendjal et Kpendjal-Ouest*, *Oti et Oti-Sud*.

**Électricité.** Taux publiés par groupe de préfectures (2018 à 2021), rattachés aux 39 préfectures de 2022. Le nombre de personnes sans accès est une estimation (taux appliqué à la population 2022).

**Cartographie.** Contours OCHA/HDX Togo COD-AB (millésime 2020, licence CC BY-IGO), harmonisés aux 39 codes préfectoraux du RGPH 2022 : « Lomé Commune » est rattachée à Golfe et « Plaine du Mô » à Mô. Les contours servent de repère et ne sont pas certifiés comme limites légales de 2022. Le fond Carto / OpenStreetMap nécessite une connexion internet.

**Agences.** 93 agences géolocalisées (59 TdE, 34 CEET) rattachées aux préfectures et communes par leur nom. Les agences en construction ou inachevées sont exclues des indicateurs par habitant.

**État civil et identité.** Les séries sont nationales. Le repère territorial proposé est une allocation illustrative au prorata de la population 2022, sans information sur les naissances, demandes, délivrances ou accès locaux ; il ne permet pas de mesurer des inégalités d’accès entre préfectures.

**Indice de besoin.** Trois piliers de 0 à 100 (électricité, densité d’agences plafonnée au 95e centile, couverture des communes), poids réglables, robustesse testée sur 5 000 pondérations aléatoires (graine fixe).""")
    q=pd.DataFrame([('Population 2022','Libellé « TOTOAL AVE » (Avé) et deux communes numérotées Amou 2 et Est-Mono 1 en double','Corrigés (Avé, Amou 3, Est-Mono 3)'),    ('Population 2022','Danyi 1 et Danyi 2 sont groupées en une ligne dans la source (116 unités communales au lieu de 117 communes officielles)','Signalé explicitement ; total population conservé, ventilation entre les deux communes non inventée'),
        ('Croissance 2010–2022','Wawa +0,3 %, Agou +1,1 %, Danyi +3,9 % ; Zio +68 %, Cinkassé +64 %, Tchamba +52 %','Marqués « atypiques » : changement de limites possible'),('Électricité','Taux partagés par groupes de préfectures ; nombre d’abonnés 2021 absent','Taux partagé signalé dans la fiche territoire'),('Électricité','Taux supérieurs à 100 % : Zio 2021 (106,8 %) et Agoé-Nyivé 2019 (106,5 %)','Plafonnés à 100 % ; Zio présente aussi une croissance de population atypique (+68 %)'),
        ('Agences','Statut inconnu pour 8 agences TdE et 7 CEET ; 4 en construction ou inachevées','Les statuts inconnus sont conservés, les chantiers exclus'),('État civil','Valeurs aberrantes (2015, 2016, 2018, 2019) et libellé dupliqué avec deux ordres de grandeur','Marquées et exclues des conclusions'),
        ('Documents d’identité','CNI et cartes professionnelles absentes en 2021','Aucune valeur inventée'),('État civil, identité','Séries nationales uniquement','Allocation territoriale au prorata de la population, explicitement modélisée ; aucun accès local observé')],columns=['Jeu de données','Problème repéré','Traitement'])
    st.markdown('#### Alertes qualité'); st.dataframe(q,hide_index=True,width='stretch')
    st.markdown('#### Charte graphique thématique')
    st.markdown(''.join(f"<span class='chip'><i style='background:{c}'></i>{t}</span>" for t,c in [('Eau · agences TdE',THEME['eau']),('Électricité · CEET et taux d’accès',THEME['electricite']),('État civil et identité',THEME['etat_civil']),('Population et territoire',THEME['population']),('Alerte, besoin fort',THEME['alerte']),('Progrès, situation favorable',THEME['progres'])]),unsafe_allow_html=True)
    st.caption('Chaque service public garde la même couleur dans toutes les vues : bleu pour l’eau, ambre pour l’électricité, violet pour l’état civil. Les cartes utilisent des dégradés de la même famille (bleus pour la population, ambres pour l’électricité, rouges orangés pour l’indice de besoin). Les couleurs des régions servent uniquement à les distinguer dans les classements.')
    st.markdown('#### Sources'); st.dataframe(pd.DataFrame([('Population 2022','observationdata-kwwolwb (1).csv'),('Population 2010','observationdata-sapxctg.csv'),('Accès à l’électricité','observationdata-puncgpd.csv'),('Agences CEET','file-agences-ceet-23-12-2024-11-06-42.csv'),('Agences TdE','file-agences-togolaise-des-eaux-tde-19-12-2024-17-48-23.csv'),('État civil','observationdata-vrsicxf.csv'),('Documents d’identité','observationdata-fsemhj.csv'),('Contours préfectoraux','OCHA/HDX Togo COD-AB, 2020 · CC BY-IGO')],columns=['Thème','Fichier']),hide_index=True,width='stretch')
