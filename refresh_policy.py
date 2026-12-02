"""Auto-refresh eligibility. No network calls; UTC+7 timestamps."""
import pandas as pd
TZ = 'Asia/Ho_Chi_Minh'

def is_lo(stamp):
    t = pd.Timestamp(stamp)
    if t.tzinfo is None: raise ValueError('Timezone required')
    t = t.tz_convert(TZ)
    m = t.hour * 60 + t.minute
    return t.weekday() < 5 and (555 <= m < 690 or 780 <= m < 870)

def should_refresh(now, candidate, analyzed, follow_latest=True):
    if not follow_latest or candidate is None or pd.isna(candidate): return False
    now, candidate = pd.Timestamp(now), pd.Timestamp(candidate)
    if not is_lo(now) or not is_lo(candidate): return False
    if not 0 <= (now-candidate).total_seconds() <= 120: return False
    return analyzed is None or pd.isna(analyzed) or candidate > pd.Timestamp(analyzed)

def age_text(seconds):
    m = max(0, int(seconds)//60)
    d,m = divmod(m,1440); h,m = divmod(m,60)
    return ' '.join(([f'{d} ngày'] if d else [])+([f'{h} giờ'] if h else [])+[f'{m} phút'])
