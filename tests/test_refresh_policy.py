import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from refresh_policy import should_refresh, age_text

def t(h): return '2026-11-30T'+h+'+07:00'
def test_new(): assert should_refresh(t('10:00:00'),t('09:59:50'),t('09:58:00'))
def test_same(): assert not should_refresh(t('10:00:00'),t('09:59:50'),t('09:59:50'))
def test_stale(): assert not should_refresh(t('10:00:00'),t('09:55:00'),None)
def test_lunch(): assert not should_refresh(t('12:00:00'),t('11:29:50'),None)
def test_weekend(): assert not should_refresh('2026-11-28T10:00:00+07:00','2026-11-28T09:59:50+07:00',None)
def test_history(): assert not should_refresh(t('10:00:00'),t('09:59:50'),None,False)
def test_future(): assert not should_refresh(t('10:00:00'),t('10:00:01'),None)
def test_age(): assert age_text(93600)=='1 ngày 2 giờ 0 phút'
