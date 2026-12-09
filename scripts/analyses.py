import pandas as pd, numpy as np, re, sys
sys.path.insert(0,'scripts')
from territoire import norm
PF=pd.read_csv('analysis/prefectures_2022.csv').set_index('prefecture'); ag=pd.read_csv('analysis/agences_clean.csv')
d22=__import__('parse2022').parse2022(); COM=d22[d22.niveau=='commune'][['nom','prefecture','pop']].copy(); COM['key']=COM.nom.map(norm)
ag['commune']=ag.commune.replace({'DANYI 1':'DANYI 1+DANYI 2'}); ag['commune']=ag.commune.map(norm)
# --- agences par préfecture / commune
act=ag[ag.statut.isin(['En service','Non renseigné'])]            # exclut en construction / inachevé
for op in ('TdE','CEET'): PF['ag_'+op]=act[act.operateur==op].groupby('prefecture').size().reindex(PF.index).fillna(0).astype(int)
PF['ag_total']=PF.ag_TdE+PF.ag_CEET; PF['ag_pour_100k']=PF.ag_total/PF.pop2022*1e5
PF['hab_par_agence']=np.where(PF.ag_total>0,PF.pop2022/PF.ag_total.replace(0,np.nan),np.nan)
cov=act.groupby('commune').operateur.nunique(); COM['n_op']=COM.key.map(cov).fillna(0).astype(int)
cs=COM.groupby('prefecture').agg(communes=('nom','count'),communes_couvertes=('n_op',lambda s:(s>0).sum()),communes_2op=('n_op',lambda s:(s>1).sum()))
PF=PF.join(cs); PF['couverture_communes_pct']=PF.communes_couvertes/PF.communes*100
COM.to_csv('analysis/communes_2022.csv',index=False)
# --- électricité : tendance et projection
y=np.array([2018,2019,2020,2021]); X=PF[[f'elec_{k}' for k in y]].values
sl=np.array([np.polyfit(y,r,1)[0] for r in X]); PF['elec_pente_pt_an']=sl
PF['elec_annee_95']=np.where((sl>0.2),2021+(95-PF.elec_2021)/np.where(sl>0.2,sl,np.nan),np.nan); PF.loc[PF.elec_2021>=95,'elec_annee_95']=2021
PF['sans_elec']=PF.pop2022*(1-PF.elec_2021/100)
# --- Lorenz / Gini pondéré par la population (accès = agences par habitant)
def lorenz(pop,acc):
    o=np.argsort(acc/pop); p=np.r_[0,np.cumsum(pop[o])/pop.sum()]; a=np.r_[0,np.cumsum(acc[o])/acc.sum()]
    return p,a,1-2*np.trapezoid(a,p)
p,a,gini_ag=lorenz(PF.pop2022.values.astype(float),PF.ag_total.values.astype(float))
pd.DataFrame({'part_population':p,'part_agences':a}).to_csv('analysis/lorenz_agences.csv',index=False)
# gini électricité (taux appliqué à la population): concentration des personnes sans accès
w=PF.pop2022.values.astype(float); s=PF.sans_elec.values; o=np.argsort(PF.elec_2021.values); pp=np.r_[0,np.cumsum(w[o])/w.sum()]; ss=np.r_[0,np.cumsum(PF.pop2022.values[o]*PF.elec_2021.values[o]/100)/ (PF.pop2022*PF.elec_2021/100).sum()]
gini_el=1-2*np.trapezoid(ss,pp); pd.DataFrame({'part_population':pp,'part_personnes_avec_acces':ss}).to_csv('analysis/lorenz_electricite.csv',index=False)
# --- indice d'accès aux services (3 piliers) + robustesse
def mm(x): return (x-x.min())/(x.max()-x.min())*100
PF['p_elec']=mm(PF.elec_2021); PF['p_agences']=mm(PF.ag_pour_100k.clip(upper=PF.ag_pour_100k.quantile(.95))); PF['p_couv']=PF.couverture_communes_pct
W0=np.array([.4,.3,.3]); comp=PF[['p_elec','p_agences','p_couv']].values
PF['indice_acces']=comp@W0; PF['besoin']=100-PF.indice_acces; PF['rang_besoin']=PF.besoin.rank(ascending=False,method='min').astype(int)
rng=np.random.default_rng(42); Wd=rng.dirichlet([1,1,1],5000); ranks=np.array([(100-comp@w_).argsort().argsort() for w_ in Wd])  # 0 = plus grand besoin
n=len(PF); PF['rang1_pct']=(ranks==n-1).mean(0)*0  # placeholder remplacé
best=(-(100-comp@Wd.T)).T.argsort(1).argsort(1)  # rang 0 = besoin le plus fort
PF['top5_pct']=(best<5).mean(0)*100; PF['top10_pct']=(best<10).mean(0)*100; PF['premier_pct']=(best==0).mean(0)*100; PF=PF.drop(columns='rang1_pct')
PF.reset_index().to_csv('analysis/prefectures_scores.csv',index=False)
# --- régions
R=PF.groupby('region').agg(pop2022=('pop2022','sum'),ag_total=('ag_total','sum'),sans_elec=('sans_elec','sum'),prefs=('pop2022','count')); R['ag_pour_100k']=R.ag_total/R.pop2022*1e5; R['elec_pondere']=100-R.sans_elec/R.pop2022*100
R['part_pop_pct']=R.pop2022/R.pop2022.sum()*100; R.reset_index().to_csv('analysis/regions_2022.csv',index=False)
# --- état civil : nettoyage + anomalies
e=pd.read_csv('data/raw/observationdata-vrsicxf.csv'); e['indicateur']=e.indicateur.str.replace(r' \(collectées.*\)','',regex=True).str.replace(r'\s+',' ',regex=True).str.strip()
e['sexe']=e.sexe.replace({'Tota':'Total'}); e['serie']=e.groupby(['indicateur','sexe','Date']).cumcount()+1; e['serie_double']=e.groupby('indicateur').serie.transform('max')>1

def zfl(g):                                    # valeur aberrante = rapport > 8 ou < 1/8 à la médiane de la série, ou 0 isolé
    m=g[g.sexe=='Total'].groupby(['indicateur','serie']).Value.median(); g=g.join(m.rename('med'),on=['indicateur','serie']); g['anomalie']=(g.Value<=0)|(g.Value>8*g.med)|(g.Value<g.med/8); return g
e=zfl(e); e.to_csv('analysis/etat_civil_clean.csv',index=False)
f=pd.read_csv('data/raw/observationdata-fsemhj.csv'); f['Date']=f.Date.astype(int); 
nat={2010:6191155,2022:8095498}; yrs=np.arange(2014,2023); popn=pd.Series(nat[2010]*(nat[2022]/nat[2010])**((yrs-2010)/12),index=yrs)
fw=f.pivot_table(index='Date',columns='type',values='Value'); fw['pop_interp']=popn; fw['CNI_pour_1000']=fw['Cartes Nationales d’identité']/fw.pop_interp*1000; fw['Passeports_pour_1000']=fw['Passeports']/fw.pop_interp*1000
fw.reset_index().to_csv('analysis/documents_identite.csv',index=False)
print('Gini agences (pondéré pop):',round(gini_ag,3),'| concentration électricité (Gini):',round(gini_el,3))
print(R.round(1).to_string())
print('préfectures sans aucune agence:',(PF.ag_total==0).sum(),'| sans CEET',(PF.ag_CEET==0).sum(),'| sans TdE',(PF.ag_TdE==0).sum(),'| communes couvertes',int(PF.communes_couvertes.sum()),'/',int(PF.communes.sum()), '| 2 opérateurs',int(PF.communes_2op.sum()))
t=PF.sort_values('besoin',ascending=False)[['region','pop2022','elec_2021','ag_pour_100k','couverture_communes_pct','indice_acces','premier_pct','top5_pct']].head(10); print(t.round(1).to_string())
print('Pop sans électricité (2021, taux appliqués):',int(PF.sans_elec.sum()),'soit',round(PF.sans_elec.sum()/PF.pop2022.sum()*100,1),'%')
print(PF.sort_values('elec_2021')[['elec_2018','elec_2021','elec_pente_pt_an','elec_annee_95']].head(8).round(1).to_string())
print(e[e.anomalie&(e.sexe=='Total')][['indicateur','Date','Value']].to_string())
print(fw[['CNI_pour_1000','Passeports_pour_1000']].round(1).T.to_string())

