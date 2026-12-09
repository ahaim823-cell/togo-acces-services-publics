import pandas as pd, numpy as np, re, sys, json
sys.path.insert(0,'scripts')
from territoire import build, norm
d22,P,A,o=build()
# Preserve the census hierarchy at canton level for territorial size analysis.
d22[d22.niveau=='canton'][['nom','prefecture','commune','region','pop']].rename(
    columns={'nom':'canton'}
).to_csv('analysis/cantons_2022.csv',index=False)
UNIT={'GOLFE':'DAGL','AGOE-NYIVE':'DAGL','KPENDJAL':'KPENDJAL + OUEST','KPENDJAL-OUEST':'KPENDJAL + OUEST','OTI':'OTI + SUD','OTI-SUD':'OTI + SUD'}
u=lambda p:UNIT.get(p,p)
# --- populations comparables 2010 / 2022
A['unite']=A.prefecture.map(lambda p:u(p)); a10=A.groupby('unite').pop2010.sum(); a10['DAGL']+=o['LOME']
P['unite']=P.prefecture.map(u); a22=P.groupby('unite').pop2022.sum()
U=pd.DataFrame({'pop2010':a10,'pop2022':a22}); U['croissance_pct']=(U.pop2022/U.pop2010-1)*100; U['taux_annuel_pct']=((U.pop2022/U.pop2010)**(1/12)-1)*100
reg_of=P.drop_duplicates('unite').set_index('unite').region; U['region']=reg_of
U['prefectures_2022']=P.groupby('unite').prefecture.apply(lambda s:' + '.join(s)); U.reset_index().rename(columns={'index':'unite'}).to_csv('analysis/unites_comparables_2010_2022.csv',index=False)
# --- préfectures 2022
C=d22[d22.niveau=='commune'].groupby('prefecture').agg(n_communes=('nom','count'),commune_min=('pop','min'),commune_max=('pop','max'))
K=d22[d22.niveau=='canton'].groupby('prefecture').agg(n_cantons=('nom','count'))
PF=P.set_index('prefecture').join(C).join(K); PF['part_pop_pct']=PF.pop2022/PF.pop2022.sum()*100
PF=PF.join(U[['croissance_pct','taux_annuel_pct']],on='unite'); PF['rang_pop']=PF.pop2022.rank(ascending=False).astype(int)
# --- électricité
G={'GOLFE':'LOME COMMUNE + GOLFE','AGOE-NYIVE':'AGOENYIVE','LACS':'LACS + BAS-MONO','BAS-MONO':'LACS + BAS-MONO','OGOU':'OGOU + ANIE','ANIE':'OGOU + ANIE','EST-MONO':'EST MONO','HAHO':'HAHO + MOYEN MONO','MOYEN-MONO':'HAHO + MOYEN MONO','SOTOUBOUA':'SOTOUBOUA + PLAINE DE MO','MO':'SOTOUBOUA + PLAINE DE MO','KPENDJAL':'KPENDJAL + KPENDJAL OUEST','KPENDJAL-OUEST':'KPENDJAL + KPENDJAL OUEST','OTI':'OTI + OTI SUD','OTI-SUD':'OTI + OTI SUD'}
el=pd.read_csv('data/raw/observationdata-puncgpd.csv'); el['pref_norm']=el['préfecture'].map(norm)
tx=el[el['libellés'].str.startswith('Taux')].pivot_table(index='pref_norm',columns='Date',values='Value'); ab=el[el['libellés'].str.startswith('Nombre')].pivot_table(index='pref_norm',columns='Date',values='Value')
missing=[p for p in PF.index if norm(G.get(p,p)) not in tx.index]; print('préfectures sans taux électricité:',missing)
PF['groupe_elec']=[norm(G.get(p,p)) for p in PF.index]; PF['elec_partage']=PF.groupe_elec.map(PF.groupe_elec.value_counts())>1
for y in (2018,2019,2020,2021):
    PF[f'elec_brut_{y}']=PF.groupe_elec.map(tx[y]); PF[f'elec_{y}']=PF[f'elec_brut_{y}'].clip(upper=100)   # un taux d'accès ne peut dépasser 100 %
PF['elec_depasse_100']=(PF[[f'elec_brut_{y}' for y in (2018,2019,2020,2021)]]>100).any(axis=1)
# --- agences
def load(f,op):
    x=pd.read_csv(f); x['operateur']=op; g=x.geometry.str.extract(r'POINT \(([-\d.]+) ([-\d.]+)\)').astype(float); x['lon'],x['lat']=g[0],g[1]; return x
ag=pd.concat([load('data/raw/file-agences-togolaise-des-eaux-tde-19-12-2024-17-48-23.csv','TdE'),load('data/raw/file-agences-ceet-23-12-2024-11-06-42.csv','CEET')],ignore_index=True)
ag['prefecture']=ag.prefecture_nom_bdd.map(norm); ag['commune']=ag.commune_nom_bdd.map(norm)
ag['region']=ag.region_nom_bdd.map(norm); ag['statut']=ag.activite_statut.str.strip('{}').replace({'Utilise':'En service','N/a':'Non renseigné','Nsp':'Non renseigné','En construction':'En construction','Inacheve':'Inachevé'})
print('agences hors préfectures 2022:',sorted(set(ag.prefecture)-set(PF.index)))
print('agences hors communes 2022:',sorted(set(ag.commune)-set(d22[d22.niveau=='commune'].nom.map(norm))))
ag.to_csv('analysis/agences_clean.csv',index=False)
PF.reset_index().to_csv('analysis/prefectures_2022.csv',index=False)
print(PF[['region','pop2022','n_communes','n_cantons','croissance_pct','groupe_elec','elec_2021']].head(8).to_string())
print(ag.groupby(['operateur','statut']).size())

import json
nat=tx.loc['ENSEMBLE DU PAYS']; json.dump({'elec':{int(k):float(v) for k,v in nat.items()}},open('analysis/national.json','w'))
