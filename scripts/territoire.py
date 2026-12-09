import pandas as pd, re, unicodedata, sys
sys.path.insert(0,'scripts')
from parse2022 import parse2022
def norm(x): 
    x=unicodedata.normalize('NFKD',str(x)).encode('ascii','ignore').decode().upper().strip()
    return re.sub(r'\s+',' ',x.replace("’","'"))
PREF10={'MARITIME':['GOLFE','LACS','BAS-MONO','VO','YOTO','ZIO','AVE'],'PLATEAUX':['OGOU','ANIE','EST-MONO','AKEBOU','WAWA','AMOU','DANYI','KPELE','KLOTO','AGOU','HAHO','MOYEN-MONO'],
 'CENTRALE':['TCHAOUDJO','TCHAMBA','SOTOUBOUA','BLITTA','MO'],'KARA':['KOZAH','BINAH','DOUFELGOU','KERAN','DANKPEN','BASSAR','ASSOLI'],'SAVANES':['TONE','CINKASSE','KPENDJAL','OTI','TANDJOARE']}
def pop2010(path='data/raw/observationdata-sapxctg.csv'):
    s=pd.read_csv(path); n=s.indicateurs.tolist(); v=s.Value.tolist(); out={}; reg=None
    out['LOME']=v[n.index('LOME')]
    for i,(x,val) in enumerate(zip(n,v)):
        if x in PREF10: reg=x; out[('R',x)]=val; continue
        if reg:
            nm='MO' if x.startswith('Sous Prefecture de MO') else x
            if nm in PREF10[reg] and (reg,nm) not in out: out[(reg,nm)]=val
    return out
def build():
    d22=parse2022(); P=d22[d22.niveau=='prefecture'][['nom','region','pop']].rename(columns={'nom':'prefecture','pop':'pop2022'})
    o=pop2010(); rows=[]
    for reg,lst in PREF10.items():
        for p in lst: rows.append((reg,p,o[(reg,p)]))
    A=pd.DataFrame(rows,columns=['region2010','prefecture','pop2010'])
    return d22,P,A,o
if __name__=='__main__':
    d22,P,A,o=build()
    for r in PREF10: print(r,o[('R',r)],int(A[A.region2010==r].pop2010.sum()),'| Lomé',o['LOME'])
    print(len(A),'préfectures 2010; Togo 2010 =',int(A.pop2010.sum()+o['LOME']),'(source 6191155)')
