"""Régénère toutes les tables d'analyse depuis les CSV bruts : python scripts/run_all.py"""
import subprocess, sys
for s in ('build_data.py','analyses.py'): subprocess.run([sys.executable,'scripts/'+s],check=True,stdout=subprocess.DEVNULL)
print('Tables régénérées dans analysis/')
