"""Read-only market breadth and index summaries from NEO SQLite."""
from pathlib import Path
import sqlite3
import pandas as pd
try:
    from .db_loader import ensure_db
except ImportError:
    from db_loader import ensure_db
ROOT=Path(__file__).resolve().parents[1]
DB=ROOT/'data/riskradar.db'

def summarize_market(df):
    d=df.copy()
    for c in ['advances','declines','no_change']:
        d[c]=pd.to_numeric(d[c],errors='coerce').where(lambda s:s.ge(0))
    n=d[['advances','declines','no_change']].sum(axis=1,min_count=3)
    d['breadth_count']=n
    d['advance_pct']=100*d.advances/n.where(n>0)
    d['decline_pct']=100*d.declines/n.where(n>0)
    d['net_breadth_pct']=100*(d.advances-d.declines)/n.where(n>0)
    return d

def latest_market(db=DB):
    db=ensure_db(db)
    with sqlite3.connect(Path(db).resolve().as_uri()+'?mode=ro',uri=True,timeout=15) as c:
        d=pd.read_sql_query('SELECT * FROM market_snapshots ORDER BY collected_at',c)
    return summarize_market(d.drop_duplicates('index_code',keep='last'))

def main():
    d=latest_market(); out=ROOT/'data/processed/latest_market_analysis.csv'; out.parent.mkdir(parents=True,exist_ok=True)
    d.drop(columns=['raw_json'],errors='ignore').to_csv(out,index=False,encoding='utf-8-sig')
    print(d[['index_code','index_value','percent_change','breadth_count','advance_pct','decline_pct','net_breadth_pct']].round(4).to_string(index=False)); print('Saved:',out)
if __name__=='__main__': main()
