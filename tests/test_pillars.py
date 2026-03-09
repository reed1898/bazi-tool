"""四柱计算单元测试"""
import json
import os
import sys
import pytest

# 项目根目录
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from lib.pillars import calculate_pillars
from lib.true_solar_time import correct_to_true_solar_time
from lib.cities import get_city_coords


def _run_chart(date_str, time_str, city, gender):
    """运行完整排盘并返回结果"""
    from datetime import datetime, timedelta, timezone
    CST = timezone(timedelta(hours=8))

    year, month, day = map(int, date_str.split("-"))
    hour, minute = map(int, time_str.split(":"))
    birth_dt = datetime(year, month, day, hour, minute, tzinfo=CST)

    lat, lon = get_city_coords(city)
    corrected_dt = correct_to_true_solar_time(birth_dt, lon)

    pillars = calculate_pillars(corrected_dt)
    return pillars


def load_fixtures():
    """加载已知命盘 fixtures"""
    fixtures_path = os.path.join(ROOT, "tests", "fixtures", "known_charts.json")
    with open(fixtures_path) as f:
        return json.load(f)


class TestKnownCharts:
    """已知命盘验证"""

    @pytest.fixture
    def fixtures(self):
        return load_fixtures()

    def test_chart_1983(self, fixtures):
        """1983-05-15 14:30 上海 男"""
        chart = fixtures[0]
        pillars = _run_chart(
            chart["input"]["date"],
            chart["input"]["time"],
            chart["input"]["city"],
            chart["input"]["gender"],
        )
        assert pillars["year"]["stem"] == chart["expected"]["year_stem"]
        assert pillars["year"]["branch"] == chart["expected"]["year_branch"]
        assert pillars["month"]["stem"] == chart["expected"]["month_stem"]
        assert pillars["month"]["branch"] == chart["expected"]["month_branch"]
        assert pillars["day"]["stem"] == chart["expected"]["day_stem"]
        assert pillars["day"]["branch"] == chart["expected"]["day_branch"]
        assert pillars["hour"]["stem"] == chart["expected"]["hour_stem"]
        assert pillars["hour"]["branch"] == chart["expected"]["hour_branch"]

    def test_chart_2000(self, fixtures):
        """2000-01-01 00:00 北京 女"""
        chart = fixtures[1]
        pillars = _run_chart(
            chart["input"]["date"],
            chart["input"]["time"],
            chart["input"]["city"],
            chart["input"]["gender"],
        )
        assert pillars["year"]["stem"] == chart["expected"]["year_stem"]
        assert pillars["year"]["branch"] == chart["expected"]["year_branch"]
        assert pillars["day"]["stem"] == chart["expected"]["day_stem"]
        assert pillars["day"]["branch"] == chart["expected"]["day_branch"]

    def test_chart_urumqi(self, fixtures):
        """1990-08-18 06:00 乌鲁木齐 — 真太阳时跨时辰"""
        chart = fixtures[2]
        pillars = _run_chart(
            chart["input"]["date"],
            chart["input"]["time"],
            chart["input"]["city"],
            chart["input"]["gender"],
        )
        assert pillars["day"]["stem"] == chart["expected"]["day_stem"]
        assert pillars["day"]["branch"] == chart["expected"]["day_branch"]
        # 关键：真太阳时从卯时(06:00)修正到寅时(03:46)
        assert pillars["hour"]["branch"] == chart["expected"]["hour_branch"]


class TestTrueSolarTime:
    """真太阳时修正测试"""

    def test_shanghai_correction(self):
        """上海(121.47°E)接近北京时间，修正量很小"""
        from datetime import datetime, timedelta, timezone
        CST = timezone(timedelta(hours=8))
        dt = datetime(2024, 6, 21, 12, 0, tzinfo=CST)
        corrected = correct_to_true_solar_time(dt, 121.4737)
        diff_minutes = (corrected - dt).total_seconds() / 60
        # 上海经度接近 120°，修正量应该在 ±15 分钟内
        assert abs(diff_minutes) < 15

    def test_urumqi_correction(self):
        """乌鲁木齐(87.62°E)修正量应该很大（约-2小时）"""
        from datetime import datetime, timedelta, timezone
        CST = timezone(timedelta(hours=8))
        dt = datetime(2024, 6, 21, 12, 0, tzinfo=CST)
        corrected = correct_to_true_solar_time(dt, 87.6168)
        diff_minutes = (corrected - dt).total_seconds() / 60
        # 乌鲁木齐比北京时间慢约 130 分钟
        assert diff_minutes < -100

    def test_harbin_correction(self):
        """哈尔滨(126.64°E)在北京时间东侧，修正为正"""
        from datetime import datetime, timedelta, timezone
        CST = timezone(timedelta(hours=8))
        dt = datetime(2024, 6, 21, 12, 0, tzinfo=CST)
        corrected = correct_to_true_solar_time(dt, 126.6424)
        diff_minutes = (corrected - dt).total_seconds() / 60
        # 哈尔滨比 120°E 偏东约 6.6°，修正量为正
        assert diff_minutes > 0


class TestSolarTerms:
    """节气计算测试"""

    def test_lichun_2024_boundary(self):
        """2024年立春边界测试 — 立春在 2024-02-04 约 16:27 CST"""
        from lib.solar_terms import get_jieqi_moment
        from datetime import datetime, timedelta, timezone
        CST = timezone(timedelta(hours=8))

        lichun = get_jieqi_moment(2024, "立春")
        # 2024 立春大约在 2月4日 16:27 CST
        expected_approx = datetime(2024, 2, 4, 16, 27, tzinfo=CST)
        diff_hours = abs((lichun - expected_approx).total_seconds()) / 3600
        # 允许 ±2 小时误差
        assert diff_hours < 2, f"立春时刻偏差 {diff_hours:.1f} 小时"

    def test_month_before_after_lichun(self):
        """立春前后月支应不同"""
        from lib.solar_terms import determine_month_zhi
        from lib.constants import DI_ZHI
        from datetime import datetime, timedelta, timezone
        CST = timezone(timedelta(hours=8))

        # 2024 立春前
        before = datetime(2024, 2, 3, 12, 0, tzinfo=CST)
        zhi_idx_before = determine_month_zhi(before)
        # determine_month_zhi 返回索引或元组，取月支索引
        if isinstance(zhi_idx_before, tuple):
            zhi_idx_before = zhi_idx_before[0]
        assert DI_ZHI[zhi_idx_before] == "丑", f"立春前应为丑月，得到 {DI_ZHI[zhi_idx_before]}"

        # 2024 立春后
        after = datetime(2024, 2, 5, 12, 0, tzinfo=CST)
        zhi_idx_after = determine_month_zhi(after)
        if isinstance(zhi_idx_after, tuple):
            zhi_idx_after = zhi_idx_after[0]
        assert DI_ZHI[zhi_idx_after] == "寅", f"立春后应为寅月，得到 {DI_ZHI[zhi_idx_after]}"
