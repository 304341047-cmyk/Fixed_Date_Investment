import pandas as pd
import numpy as np
from scipy.optimize import newton

# ==================================================================
# 工具函数（通用，所有策略共用）
# ==================================================================
# 1. 数据预处理：筛选时间范围 + 排序 + 日期索引
def filter_data_by_date(df,start_date,end_date,date_col='DATE'):

    df = df.copy()
    df[date_col] = pd.to_datetime(df[date_col])
    df = df[(df[date_col] >= pd.to_datetime(start_date)) & (df[date_col] <= pd.to_datetime(end_date))]
    df = df.sort_values(by=date_col).reset_index(drop=True)
    return df.set_index(date_col)

# 2. 计算复合年化收益率 CAGR
def calculate_cagr(start_date,end_date,total_invest,final_value):
    
    if total_invest <= 0:
        return 0.0
    days = (pd.to_datetime(end_date) - pd.to_datetime(start_date)).days
    years = days / 365.25
    return (final_value / total_invest) ** (1 / years) - 1 if years > 0 else 0.0

# 3. 计算年化内部收益率 XIRR
def calculate_xirr(cash_flows, dates):
    """计算XIRR（年化内部收益率）"""
    if not cash_flows or not dates or all(cf == 0 for cf in cash_flows):
        return 0.0

    # 转换为datetime格式
    dates = pd.to_datetime(dates)
    # 基准日期（第一个现金流日期）
    base_date = dates.min()

    # 计算每个现金流的天数差
    def npv(rate):
        total = 0.0
        for cf, date in zip(cash_flows, dates):
            days = (date - base_date).days
            total += cf / (1 + rate) ** (days / 365)
        return total

    # 使用牛顿法求解 IRR
    try:
        xirr = newton(npv, 0.1)
        if pd.isna(xirr) or np.isfinite(xirr):
            return 0.0
        return xirr
    except RuntimeError:
        return 0.0
    
# 4. 布林通道指标计算函数
def calculate_bollinger_bands(df, price_col='CLOSE', window=20, std_dev=2):
    """
    :param window: 移动平均窗口
    :param std_dev: 标准差倍数
    """
    df = df.copy()
    df['BOLL_MIDDLE'] = df[price_col].rolling(window=window).mean()
    df['BOLL_LOWER'] = df['BOLL_MIDDLE'] - df[price_col].rolling(window=window).std() * std_dev
    df['BOLL_UPPER'] = df['BOLL_MIDDLE'] + df[price_col].rolling(window=window).std() * std_dev
    
    df = df.bfill()
    df = df.ffill()
    return df

