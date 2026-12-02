"""Historical price risk from SSI daily CSVs; no API requests."""
from pathlib import Path
import argparse
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
SYMBOLS = 'ACB BID BSR CTG FPT GAS GVR HDB HPG LPB MBB MCH MSN MWG SAB SHB SSB SSI STB TCB TCX VCB VHM VIB VIC VJC VNM VPB VPL VRE'.split()


def read_close(path):
    d = pd.read_csv(path)
    if not {'symbol','date','close','source','price_adjustment'} <= set(d.columns):
        raise ValueError(f'{path}: missing columns')
    if set(d.symbol) != {path.stem} or set(d.source) != {'SSI'}:
        raise ValueError(f'{path}: invalid symbol/source')
    dates = pd.to_datetime(d.date, format='%Y-%m-%d', errors='raise')
    close = pd.to_numeric(d.close, errors='raise')
    if dates.isna().any() or dates.duplicated().any() or not np.isfinite(close).all() or (close <= 0).any():
        raise ValueError(f'{path}: invalid date/close')
    return pd.Series(close.to_numpy(), index=dates, name=path.stem).sort_index(), ';'.join(sorted(d.price_adjustment.fillna('unverified').astype(str).unique()))


def metrics(price, benchmark, rf=0.0, min_obs=60):
    """Input aligned to benchmark sessions, missing prices stay missing.
    Annual return compounds valid adjacent-session returns only; MDD uses observed prices.
    VaR/CVaR use worst ceil(5%*n) observations, positive loss convention.
    """
    r = price.pct_change(fill_method=None).dropna()
    m = benchmark.pct_change(fill_method=None)
    pairs = pd.concat([r.rename('stock'), m.rename('market')], axis=1, sort=True).dropna()
    observed = price.dropna()
    n = len(r)
    out = dict(price_observations=len(observed), return_observations=n, paired_observations=len(pairs),
               missing_sessions=int(price.isna().sum()), first_price_date=observed.index.min(), last_price_date=observed.index.max(),
               annual_return=np.nan, annual_volatility=np.nan, beta=np.nan, r_squared=np.nan, sharpe=np.nan,
               max_drawdown=np.nan, var_95=np.nan, cvar_95=np.nan, correlation=np.nan)
    if n >= min_obs:
        sd = r.std(ddof=1)
        out['annual_return'] = np.expm1(np.log1p(r).mean()*252)
        out['annual_volatility'] = sd*np.sqrt(252)
        if sd > 0:
            out['sharpe'] = (r.mean()-np.expm1(np.log1p(rf)/252))/sd*np.sqrt(252)
        out['max_drawdown'] = -(observed/observed.cummax()-1).min()
        losses = -r.sort_values().to_numpy()
        k = max(1, int(np.ceil(.05*n)))
        out['var_95'] = float(losses[k-1])
        out['cvar_95'] = float(losses[:k].mean())
    if len(pairs) >= min_obs and pairs.market.var(ddof=1) > 0:
        out['beta'] = pairs.stock.cov(pairs.market)/pairs.market.var(ddof=1)
        if pairs.stock.var(ddof=1) > 0:
            out['correlation'] = pairs.stock.corr(pairs.market)
            out['r_squared'] = out['correlation']**2
    return out


def run(input_dir, output_dir, rf=0.0):
    if not np.isfinite(rf) or rf <= -1:
        raise ValueError('annual risk-free rate must be finite and > -1')
    market, market_adj = read_close(input_dir/'VNINDEX.csv')
    rows=[]
    for symbol in SYMBOLS:
        stock, adj = read_close(input_dir/f'{symbol}.csv')
        if not stock.index.isin(market.index).all():
            raise ValueError(f'{symbol}: dates outside benchmark calendar')
        for window, dates in [('full',market.index[market.index>=stock.index.min()]),('252_sessions',market.index[-252:])]:
            p=stock.reindex(dates)
            result=metrics(p, market.reindex(dates),rf)
            rows.append(dict(symbol=symbol,window=window,window_start=dates.min(),window_end=dates.max(),calendar_sessions=len(dates),
                             source='SSI',price_adjustment=adj,benchmark_adjustment=market_adj,benchmark='VNINDEX',annual_rf=rf,
                             result_status='provisional' if result['return_observations']>=60 else 'insufficient_data',**result))
    result=pd.DataFrame(rows)
    output_dir.mkdir(parents=True,exist_ok=True)
    result.to_csv(output_dir/'historical_risk_metrics.csv',index=False,encoding='utf-8-sig')
    print(f'SUCCESS: {len(result)} rows | {result.symbol.nunique()} stocks | cutoff {market.index.max().date()}')
    print(result.loc[(result.symbol=='FPT'),['symbol','window','return_observations','beta','annual_volatility','max_drawdown','var_95','cvar_95']].to_string(index=False))
    return result


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--input',type=Path,default=None,help='SSI daily CSV directory; defaults to a complete dataset under full_v2')
    parser.add_argument('--output',type=Path,default=ROOT/'data/processed')
    parser.add_argument('--rf',type=float,default=0.0,help='annual effective rate as decimal; default zero scenario, not market estimate')
    args=parser.parse_args()
    base = ROOT/'data/historical/ssi/full_v2'
    if args.input is None:
        required = [f'{symbol}.csv' for symbol in ['VNINDEX', *SYMBOLS]]
        candidates = [base, *sorted(p for p in base.iterdir() if p.is_dir() and p.name != 'raw')] if base.is_dir() else []
        complete = [p for p in candidates if all((p / f).is_file() for f in required)]
        if base in complete:
            args.input = base
        elif len(complete) == 1:
            args.input = complete[0]
        else:
            parser.error('No unique complete SSI dataset under full_v2; specify --input explicitly.')
    run(args.input,args.output,args.rf)
