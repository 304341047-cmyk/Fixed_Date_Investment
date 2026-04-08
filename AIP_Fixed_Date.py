import pandas as pd

# 1. 定义所有有效定投日期（带顺延）
def generate_monthly_targets(current,fixed_day):
    """月定投：强制封顶到28日（任何月份都有28日）顺延规则：允许跨月，无月末限制"""
    
    target_day = min(fixed_day, 28)
    
    return pd.Timestamp(year=current.year, month=current.month, day=target_day)

def generate_weekly_targets(current,weekday):
    """按周生成目标定投日（当周指定星期）"""
    days_ahead = weekday - current.weekday()
    days_ahead += 7 if days_ahead < 0 else days_ahead
    return current + pd.Timedelta(days=days_ahead)

def get_next_trade_date(target,df_index,invest_type):
    """
    顺延规则（分类型严格执行）
    :param invest_type: monthly / weekly
    :return: 合法交易日
    """
    target = pd.Timestamp(target)
    df_index = pd.DatetimeIndex(df_index)

    if target > df_index.max():
        return None

    if invest_type == 'weekly':
        # ==================== 周定投：仅当周有效，跨周则放弃 ====================
        week_start = target - pd.Timedelta(days=target.weekday())
        week_end = week_start + pd.Timedelta(days=6)
    
        # 当周内顺延
        while target not in df_index and target <= week_end:
            target += pd.Timedelta(days=1)

        # 当周找不到 → 本周不定投
        if target not in df_index or target > week_end:
            return None

    elif invest_type == 'monthly':
        # ==================== 月定投：允许跨月顺延，无限制 ====================
        while target not in df_index and target <= df_index.max():
            target += pd.Timedelta(days=1)
    
    return target if target <= df_index.max() else None

# 2. 生成所有有效定投日期（带顺延）
def generate_invest_dates(df,invest_type,fixed_day):
    invest_dates = []
    current = df.index.min()
    final = df.index.max()

    while current <= final:
        target = None
        if invest_type == 'monthly':
            target = generate_monthly_targets(current, fixed_day)
            # 目标日若已过当月，直接跳下月
            if target < current:
                current = pd.Timestamp(year=current.year, month=current.month, day=1) + pd.DateOffset(months=1)
                continue
        elif invest_type == 'weekly':
            target = generate_weekly_targets(current, fixed_day)
        else:
            raise ValueError("投资类型必须为'monthly'或'weekly'")
        
        # 顺延到下一个交易日
        trade_date = get_next_trade_date(target, df.index, invest_type)
        
        if trade_date and trade_date <= final:
            invest_dates.append(trade_date)
        
        # 更新循环起点
        if invest_type == 'monthly':
            # 月度：按月份步进，避免跨月导致跳月
            current = pd.Timestamp(year=current.year, month=current.month, day=1) + pd.DateOffset(months=1)
        elif invest_type == 'weekly':
            # 周度：按周步进
            current = target + pd.DateOffset(weeks=1)
       
    return invest_dates

# 3. 逐日计算定投持仓
def calculate_daily_positions(df,invest_dates,invest_amount,price_col='CLOSE'):
    
    total_invest, shares = 0.0, 0.0
    records = []

    for date, row in df.iterrows():
        # 当天是定投日 → 买入
        if date in invest_dates:
            total_invest += invest_amount
            shares += invest_amount / row[price_col]
        
        # 当日收益
        market_value = shares * row[price_col]
        profit = market_value - total_invest
        profit_rate = profit / total_invest if total_invest > 0 else 0

        records.append({'DATE': date, 
                        'CLOSE': row[price_col],
                        'INVEST': date in invest_dates, 
                        'TOTAL_INVEST': total_invest,
                        'SHARES': shares, 
                        'MARKET_VALUE': market_value, 
                        'PROFIT': profit, 
                        'PROFIT_RATE': profit_rate
                        })
    
    return pd.DataFrame(records)


