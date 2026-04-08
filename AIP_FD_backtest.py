from datetime import date
import pandas as pd
import numpy as np
import Fixed_Date_Investment.AIP_Fixed_Date as AIP_Fixed_Date
import Fixed_Date_Investment.General_Function as General_Function
import matplotlib.pyplot as plt
from matplotlib.dates import DateFormatter

# ==================================================================
# 主策略函数：定期定投
# ==================================================================
def regular_invest_backtest(
        df:pd.DataFrame,
        start_date:str,
        end_date:str,
        invest_type:str,
        fixed_day:int,
        invest_amount:float,
        date_col:str='DATE',
        price_col:str='CLOSE'
    ):

    """
    :param invest_type: monthly 每月 / weekly 每周
    :param fixed_day: 月1-28 / 周0=周一 ~ 4=周五/ 避免周五定投导致定投次数减少
    """
    
    df = General_Function.filter_data_by_date(df, start_date, end_date, date_col)
    invest_dates = AIP_Fixed_Date.generate_invest_dates(df, invest_type, fixed_day)
    daily_positions = AIP_Fixed_Date.calculate_daily_positions(df, invest_dates, invest_amount, price_col)
    total_value = daily_positions['MARKET_VALUE'].iloc[-1]
    total_invest = daily_positions['TOTAL_INVEST'].iloc[-1]
    cagr = General_Function.calculate_cagr(start_date, end_date, total_invest, total_value)

    summary = {"投资类型": invest_type,
               "定投次数": len(invest_dates), 
               "累计投入": total_invest, 
               "最终市值": total_value, 
               "绝对收益率":round(total_value/total_invest - 1, 4),
               "复合年化收益率(CAGR)": round(cagr, 4)}

    print(f"""
    ========================================
    投资时间段：{start_date} 至 {end_date}
    定投次数：{summary["定投次数"]}
    累计投入：{summary["累计投入"]:>14,.2f}
    最终市值：{summary["最终市值"]:>14,.2f}
    绝对收益率：{summary["绝对收益率"]:>12.2%}
    复合年化(CAGR)：{summary["复合年化收益率(CAGR)"]:>8.2%}
    ========================================
    """)
    
    return daily_positions ,summary

df = pd.read_excel('D:/Strategy/Periods/000300perf.xlsx')
start_date = '2015-01-01'
end_date = '2025-12-31'
daily_positions, summary = regular_invest_backtest(df, start_date, end_date, 'monthly', 12, 1000,price_col='CLOSE')
results_df = pd.DataFrame(daily_positions)
results_df.set_index('DATE', inplace=True)
results_df.to_excel('D:\\Strategy\\Periods\\hs300_monthly_invest_results.xlsx')




# ---------------------- 绘图(分年度展示) ----------------------
def plot_investment_performance_by_year(df, start_date, end_date,results_list):
    start_year = int(start_date[:4])
    end_year = int(end_date[:4])
    years_list = []    # 存储年份
    results_list = []  # 存储每年结果

    for year in range(start_year, end_year + 1):
        start_date = f'{year}-01-01'
        end_date = f'{year}-12-31'
        daily_positions, summary = regular_invest_backtest(df, start_date, end_date, 'monthly', 12, 1000, price_col='CLOSE')
        years_list.append(year)
        results_list.append(summary)


    data1 = [item['复合年化收益率(CAGR)'] for item in results_list]
    colors = ["red" if v > 0 else "green" for v in data1]


    plt.rcParams["font.family"] = ["SimHei"]
    plt.figure(figsize=(14, 7))
    bars = plt.bar(years_list, data1, color=colors, width=0.6)
    # 在每个柱子上方显示数值
    for bar, val in zip(bars, data1):
        height = bar.get_height()
        # 格式化：保留1位小数 + 百分号
        plt.text(
            bar.get_x() + bar.get_width() / 2,
            height,
            f"{val*100:.1f}%",  # 关键：百分比格式
            ha="center",
            va="bottom",
            fontsize=10,
            fontweight="bold"
        )

    # 图表样式
    plt.title(f"{start_year}-{end_year} 复合年化收益率(CAGR) 年度对比柱状图", fontsize=16, pad=20)
    plt.xlabel("年份",fontsize=12)
    plt.ylabel("数值",fontsize=12)
    plt.xticks(years_list, rotation=45)
    plt.grid(axis='y', alpha=0.3)
    plt.tight_layout()
    plt.show()

plot_investment_performance_by_year(df, start_date, end_date, results_df)
# ---------------------- 绘图(收益率与价格变化) ----------------------
def plot_rate_vs_close(df_result):
    """
    画图：累计收益率走势 + 收盘价走势 + 定投买入点
    df_result: 必须包含 DATE, CLOSE, PROFIT_RATE, INVEST
    """
    plt.rcParams['font.sans-serif'] = ['SimHei']
    plt.rcParams['axes.unicode_minus'] = False

    # 数据
    dates = pd.to_datetime(df_result['DATE'])
    close = df_result['CLOSE']
    return_rate = df_result['PROFIT_RATE']  # 累计收益率
    buy_points = df_result[df_result['INVEST'] == True]

    # 创建画布
    fig, ax1 = plt.subplots(figsize=(14, 6))

    # 左Y轴：收盘价（蓝色）
    ax1.plot(dates, close, color='#1f77b4', linewidth=1.2, label='收盘价')
    ax1.set_ylabel('收盘价', color='#1f77b4')
    ax1.tick_params(axis='y', labelcolor='#1f77b4')

    # 右Y轴：收益率（红色）
    ax2 = ax1.twinx()
    ax2.plot(dates, return_rate, color='#ff4500', linewidth=2, label='累计收益率')
    ax2.set_ylabel('累计收益率', color='#ff4500')
    ax2.tick_params(axis='y', labelcolor='#ff4500')

    # 标记定投买点（在收盘价上标记红点）
    if not buy_points.empty:
        ax1.scatter(buy_points['DATE'], buy_points['CLOSE'],
                    color='red', s=50, zorder=5, label='定投买入点')

    # 合并图例
    lines1, labels1 = ax1.get_legend_handles_labels()
    lines2, labels2 = ax2.get_legend_handles_labels()
    ax1.legend(lines1 + lines2, labels1 + labels2, loc='best')

    plt.title('定投收益率走势 & 收盘价 & 买入点位', fontsize=14)
    plt.tight_layout()
    plt.show()


results_df = results_df.reset_index()  # 确保DATE是列而非索引
plot_rate_vs_close(results_df)