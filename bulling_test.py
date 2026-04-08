import pandas as pd
import numpy as np
from datetime import datetime,timedelta
import Fixed_Date_Investment.AIP_Fixed_Date as AIP_Fixed_Date
import Fixed_Date_Investment.General_Function as General_Function
import matplotlib.pyplot as plt
from matplotlib.dates import DateFormatter

# ==========================================
# 【布林通道定投策略：核心函数】
# ==========================================

def bollinger_bands_strategy(
        df, 
        start_date,
        end_date,
        invest_dates,
        date_col='DATE',
        price_col='CLOSE',
        boll_middle_col='BOLL_MIDDLE',
        boll_upper_col='BOLL_UPPER',
        boll_lower_col='BOLL_LOWER'
        ):

    df = df.reset_index()
    df[date_col] = pd.to_datetime(df[date_col])
    start_date = pd.to_datetime(start_date)
    end_date = pd.to_datetime(end_date)
    invest_dates = pd.to_datetime(invest_dates).tolist()

    # 2. 策略变量初始化
    total_invest = 0.0
    cash = 0.0
    shares = 0.0
    total_invest = 0.0
    is_stopped = False
    records = []

    period_count = 0
    period_record = []
    period_cash_flows = []
    period_cash_flow_dates = []
    daily_cash_flow = 0.0
    period_invest = 0.0
    period_stock_value = 0.0
    period_cash_balance = 0.0
    invest_count = 0  # 新增：统计累计定投买入次数

    for idx, row in df.iterrows():
        date = row[date_col]
        price = row[price_col]
        boll_upper = row[boll_upper_col]
        boll_lower = row[boll_lower_col]
        boll_middle = row[boll_middle_col]
        action = "hold"
        
        # 再入场机制：清仓后，价格回到布林中轨下方重启定投
        if is_stopped and price <= boll_middle:
            is_stopped = False
            action = "restart"
            period_invest = 0.0
            period_stock_value = 0.0
            period_cash_balance = 0.0
            invest_count = 0  # 重启定投时重置买入次数

        # 仅在定投日执行交易
        if date in invest_dates and not is_stopped:
            daily_cash_flows = 0.0
            # 计算价格相对布林通道的位置
            price_position = (price - boll_middle) / (boll_upper - boll_lower + 1e-6)  # 归一化到0-1

            # 买入档位（布林下轨及下方=低估，越跌越买）
            if price <= boll_lower:
                buy = 2000.0
                shares += buy / price
                total_invest += buy
                period_invest += buy
                invest_count += 1  # 买入次数+1
                action = "buy_2000"
                period_cash_flows.append(-buy)
                period_cash_flow_dates.append(date)
                daily_cash_flow -= buy

            elif price <= boll_middle:
                buy =1000
                shares += buy / price
                total_invest += buy
                period_invest += buy
                invest_count += 1  # 买入次数+1
                action = "buy_1000"
                period_cash_flows.append(-buy)
                period_cash_flow_dates.append(date)
                daily_cash_flow -= buy
            
            elif price <= boll_upper:
                buy = 500.0
                shares += buy / price
                total_invest += buy
                period_invest += buy
                invest_count += 1  # 买入次数+1
                action = "buy_500"
                period_cash_flows.append(-buy)
                period_cash_flow_dates.append(date)
                daily_cash_flow -= buy

            current_stock_value = shares * price
            total_cost = total_invest - cash
            profit_rate = 0
            if total_cost > 0:
                profit_rate = (current_stock_value + cash - total_cost) / total_cost

            # 卖出档位（核心修改：增加invest_count >=3 条件）
            # 条件1：价格在上轨之上 + 有持仓 + 定投次数≥3次 + 收益率达标
            if price > boll_upper and shares > 0 and invest_count >= 6:
                if 0.15 < profit_rate <= 0.25:
                    sell_share = shares * (1/3)
                    sell_amount = sell_share * price
                    cash += sell_amount
                    period_cash_balance += sell_amount
                    shares -= sell_share
                    action = "sell_1/3"
                    period_cash_flows.append(sell_amount)
                    period_cash_flow_dates.append(date)
                    daily_cash_flow += sell_amount

            # 条件2：收益率达标 + 有持仓 + 定投次数≥3次（补充非上轨但收益率达标的情况）
            elif shares > 0 and invest_count >= 6:
                if 0.25 < profit_rate <= 0.35:
                    sell_share = shares * (1/2)
                    sell_amount = sell_share * price
                    cash += sell_amount
                    period_cash_balance += sell_amount
                    shares -= sell_share
                    action = "sell_1/2"
                    period_cash_flows.append(sell_amount)
                    period_cash_flow_dates.append(date)
                    daily_cash_flow += sell_amount
            
                elif profit_rate > 0.35:
                    sell_share = shares  # 修复原代码sell_share未定义的bug
                    sell_amount = sell_share * price
                    cash += sell_amount
                    period_cash_balance += sell_amount
                    shares = 0.0
                    action = "sell_all"
                    period_cash_flows.append(sell_amount)
                    period_cash_flow_dates.append(date)
                    daily_cash_flow += sell_amount

                    is_stopped = True  # 清仓后停止定投，直到回到中轨下方重启
                    invest_count = 0  # 清仓后重置买入次数

                    period_count += 1
                    period_assets = period_cash_balance + shares * price
                    period_profit = period_assets - period_invest
                    period_record.append({
                        "period": period_count,
                        "start_date": period_cash_flow_dates[0] if period_cash_flow_dates else None,
                        "end_date": date,
                        "cash_flows": period_cash_flows.copy(),
                        "cash_flow_dates": period_cash_flow_dates.copy(),
                        "period_invest": period_invest,
                        "period_cash": period_cash_balance,
                        "period_shares": shares,
                        "period_assets": period_assets,
                        "period_profit": period_profit
                    })

                    period_cash_flows = []
                    period_cash_flow_dates = []
                    period_invest = 0.0
                    period_cash_balance = 0.0
        
        else:
            daily_cash_flow = 0.0

        if not is_stopped:
            period_stock_value = shares * price
        
        stock_value = shares * price
        total_assets = cash + stock_value
        profit = total_assets - total_invest

        records.append({
            "DATE": date,
            "CLOSE": price,
            "BOLL_LOWER": boll_lower,
            "BOLL_MIDDLE": boll_middle,
            "BOLL_UPPER": boll_upper,
            "ACTION": action,
            "TOTAL_INVEST": total_invest,
            "SHARES": shares,
            "CASH": cash,
            "STOCK_VALUE": stock_value,
            "TOTAL_ASSETS": total_assets,
            "PROFIT": profit,
            "IS_STOPPED": is_stopped,
            "DAILY_CASH_FLOWS": daily_cash_flow,
            "INVEST_COUNT": invest_count  # 新增：记录买入次数到结果中
        })

    # 处理未清仓的最后一个阶段
    if period_cash_flows:
        period_count += 1
        period_assets = period_cash_balance + (shares * df[price_col].iloc[-1])
        period_profit = period_assets - period_invest
        period_cash_flows.append(period_assets)
        period_cash_flow_dates.append(df[date_col].iloc[-1])
        period_record.append({
            "period": period_count,
            "start_date": period_cash_flow_dates[0],
            "end_date": df[date_col].iloc[-1],
            "cash_flows": period_cash_flows.copy(),
            "cash_flow_dates": period_cash_flow_dates.copy(),
            "period_invest": period_invest,
            "period_cash": period_cash_balance,
            "period_shares": shares,
            "period_assets": period_assets,
            "period_profit": period_profit
        })

    period_summary_list = []
    for period in period_record:
        # 计算XIRR
        xirr = General_Function.calculate_xirr(period["cash_flows"], period["cash_flow_dates"])
        xirr_pct =round(xirr * 100, 2) if xirr else None

        # 计算CAGR
        cagr = General_Function.calculate_cagr(period["start_date"], period["end_date"], period["period_invest"], period["period_assets"])
        cagr_pct = round(cagr * 100, 2) 
        
        period_profit = period["period_profit"]

        period_summary = ({
            "投资期": period["period"],
            "开始日期": period["start_date"],
            "结束日期": period["end_date"],
            "阶段投入": period["period_invest"],
            "阶段资产": period["period_assets"],
            "阶段利润": period["period_profit"],
            "阶段CAGR(%)": cagr_pct,
            "阶段XIRR(%)": xirr_pct
            
        })
        period_summary_list.append(period_summary)
    
    results_df = pd.DataFrame(records)
    total_invest = results_df['TOTAL_INVEST'].iloc[-1] if not results_df.empty else 0.0
    total_assets = results_df['TOTAL_ASSETS'].iloc[-1] if not results_df.empty else 0.0
    total_profit = round(total_assets - total_invest, 2)

    overall_cagr = General_Function.calculate_cagr(start_date, end_date, total_invest, total_assets)
    overall_cagr_pct = round(overall_cagr * 100, 2)
    all_cash_flows = []
    all_cash_flow_dates = []
    for period in period_record:
        all_cash_flows.extend(period["cash_flows"])
        all_cash_flow_dates.extend(period["cash_flow_dates"])
    overall_xirr = General_Function.calculate_xirr(all_cash_flows, all_cash_flow_dates)
    overall_xirr_pct = round(overall_xirr * 100, 2) if overall_xirr else 0.0

    overall_summary = {
        "策略名称": "BOLLINGER_INVESTMENT_STRATEGY",
        "开始日期": start_date,
        "结束日期": end_date,
        "总观测天数": len(invest_dates),
        "累积投入": round(total_invest, 2),
        "累积份额":round(shares, 4),
        "累积现金": round(cash, 2),
        "累积资产": round(total_assets, 2),
        "累积利润": total_profit,
        "买入次数": results_df["ACTION"].value_counts().get("buy_2000", 0) + results_df["ACTION"].value_counts().get("buy_1000", 0) + results_df["ACTION"].value_counts().get("buy_500", 0),
        "清仓次数": results_df["ACTION"].value_counts().get("sell_all", 0),
        "全周期CAGR(%)": overall_cagr_pct,
        "全周期XIRR(%)": overall_xirr_pct,
        
    }

    print("=" * 80)
    print("【各阶段详细统计】")
    for period in period_summary_list:
        print(f"""
            投资期:{period['投资期']}
            时间范围:{period['开始日期']} 至 结束日期:{period['结束日期']}
            阶段投入:{period['阶段投入']:>14.2f}
            阶段资产:{period['阶段资产']:>14.2f}
            阶段利润:{period['阶段利润']:>14.2f}
            阶段CAGR(%):{period['阶段CAGR(%)']:>11.2f}
            阶段XIRR(%):{period['阶段XIRR(%)']:>11.2f}
            """)
    print("=" * 80)
    print("【整体投资周期统计】")
    print("=" * 80)
    for k,v in overall_summary.items():
        print(f"{k}: {v}")

    return results_df, period_summary_list, overall_summary

df = pd.read_excel('D:/Strategy/Periods/000300perf.xlsx')
start_date = '2015-01-01'
end_date = '2025-12-31'
df = General_Function.filter_data_by_date(df, start_date, end_date, date_col='DATE')
invest_dates = AIP_Fixed_Date.generate_invest_dates(df, invest_type='monthly', fixed_day=1)
df = General_Function.calculate_bollinger_bands(df, price_col='CLOSE', window=20, std_dev=2)
results_df, period_summary_list, overall_summary = bollinger_bands_strategy(
    df=df,
    start_date=start_date,
    end_date=end_date,
    invest_dates=invest_dates,
    date_col='DATE',
    price_col='CLOSE',
    boll_middle_col='BOLL_MIDDLE',
    boll_upper_col='BOLL_UPPER',
    boll_lower_col='BOLL_LOWER'
)

results_df.to_excel('D:/Strategy/Periods/bollinger_strategy_results.xlsx', index=False)

# 绘图函数（无修改）
def plot_periods_comparison(period_summary_list, df_result):
    """
    绘制各投资阶段对比图（复用PE定投逻辑）
    """
    plt.rcParams['font.sans-serif'] = ['SimHei']
    plt.rcParams['axes.unicode_minus'] = False
    fig, ((ax1, ax2), (ax3, ax4)) = plt.subplots(2, 2, figsize=(20, 12))
    fig.suptitle("布林通道定投各阶段对比分析", fontsize=14, y=0.98)  

    # 提取阶段基础数据
    periods = [p["投资期"] for p in period_summary_list]
    start_dates = [pd.to_datetime(p["开始日期"]) for p in period_summary_list]  # 修复原代码strptime报错
    end_dates = [pd.to_datetime(p["结束日期"]) for p in period_summary_list]
    # 计算阶段时长（天）
    period_durations = [(end - start).days for start, end in zip(start_dates, end_dates)]
    
    # 金额类数据
    period_invest = [p["阶段投入"] for p in period_summary_list]
    period_profit = [p["阶段利润"] for p in period_summary_list]
    period_assets = [p["阶段资产"] for p in period_summary_list]
    
    # 收益率数据
    period_cagr = [p["阶段CAGR(%)"] for p in period_summary_list]
    period_xirr = [p["阶段XIRR(%)"] for p in period_summary_list]

    # ---------------------- 子图1：阶段时间长度 ----------------------
    x = np.arange(len(periods))
    ax1.set_xticks(x)
    ax1.set_xticklabels([f"{i+1}" for i in range(len(periods))])  
    ax1.bar(x, period_durations, color="#1f77b4", alpha=0.8)  
    ax1.set_title("各阶段时间长度（天）", fontsize=10)
    ax1.set_ylabel("天数")
    ax1.grid(alpha=0.3, axis='y')
    for i, v in enumerate(period_durations):
        ax1.text(x[i], v + 2, f"{v}天", ha='center', fontsize=10)

    # ---------------------- 子图2：阶段投入/利润/资产 ----------------------
    x = np.arange(len(periods))
    width = 0.25
    bars1 = ax2.bar(x - width, period_invest, width, label="阶段投入", color="#ff7f0e", alpha=0.8)
    bars2 = ax2.bar(x, period_profit, width, label="阶段利润", color="#2ca02c", alpha=0.8)
    bars3 = ax2.bar(x + width, period_assets, width, label="阶段资产", color="#d62728", alpha=0.8)
    ax2.set_title("各阶段金额对比（元）", fontsize=10)
    ax2.set_ylabel("金额（元）")
    ax2.set_xticks(x)
    ax2.set_xticklabels([f"{i+1}" for i in range(len(periods))]) 
    ax2.legend()
    ax2.grid(alpha=0.3, axis='y')
    def add_bar_labels(bars):
        for bar in bars:
            height = bar.get_height()
            ax2.text(bar.get_x() + bar.get_width()/2., height + (height*0.01 if height !=0 else 1),
                    f"{height:.0f}", ha='center', va='bottom', fontsize=9)
    add_bar_labels(bars1)
    add_bar_labels(bars2)
    add_bar_labels(bars3)

    # ---------------------- 子图3：阶段收益率对比 ----------------------
    bar_width = 0.18
    x_pos = np.arange(len(periods))
    
    bars_cagr = ax3.bar(x_pos - bar_width/2, period_cagr, width=bar_width, 
            label="CAGR(%)", color="#1f77b4", alpha=0.8)
    bars_xirr = ax3.bar(x_pos + bar_width/2, period_xirr, width=bar_width, 
            label="XIRR(%)", color="#ff7f0e", alpha=0.8)
    
    ax3.set_xticks(x_pos)
    ax3.set_xticklabels([f"{i+1}" for i in range(len(periods))]) 
    ax3.set_title("各阶段收益率对比", fontsize=10)
    ax3.set_ylabel("收益率（%）")
    ax3.legend()
    ax3.grid(alpha=0.3, axis='y')
    ax3.axhline(y=0, color="gray", linestyle=":", linewidth=1.5)
    def add_return_labels(bars):
        for bar in bars:
            height = bar.get_height()
            offset = 0.5 if height >= 0 else -1.0
            ax3.text(bar.get_x() + bar.get_width()/2., height + offset,
                    f"{height:.1f}%", ha='center', va='bottom' if height>=0 else 'top', fontsize=9)
    add_return_labels(bars_cagr)
    add_return_labels(bars_xirr)

    # ---------------------- 子图4：阶段收盘价涨跌幅度 ----------------------
    close_changes = []
    df_result["DATE"] = pd.to_datetime(df_result["DATE"])
    for i, period in enumerate(period_summary_list):
        start_dt = pd.to_datetime(period["开始日期"])
        end_dt = pd.to_datetime(period["结束日期"])
        period_close = df_result[(df_result["DATE"] >= start_dt) & (df_result["DATE"] <= end_dt)]["CLOSE"]
        if not period_close.empty:
            start_close = period_close.iloc[0]
            end_close = period_close.iloc[-1]
            change_pct = (end_close - start_close) / start_close * 100
            close_changes.append(change_pct)
        else:
            close_changes.append(0)
    x = np.arange(len(periods))
    ax4.set_xticks(x)
    ax4.set_xticklabels([f"{i+1}" for i in range(len(periods))])
    bars_change = ax4.bar(x, close_changes, color=["green" if x > 0 else "red" for x in close_changes], alpha=0.8)
    ax4.set_title("各阶段收盘价涨跌幅", fontsize=10)
    ax4.set_ylabel("涨跌幅（%）")
    ax4.grid(alpha=0.3, axis='y')
    ax4.axhline(y=0, color="black", linestyle="-", linewidth=1)
    for i, v in enumerate(close_changes):
        ax4.text(x[i], v + (1 if v > 0 else -1), f"{v:.1f}%", ha='center', fontsize=10)

    plt.tight_layout()
    plt.savefig("BOLL定投_各阶段对比分析.png", dpi=300, bbox_inches='tight')
    plt.show()

def plot_overall_strategy_performance(df_result):
    """
    绘制整体策略表现图（4:1 比例终极清爽版）
    上图：收盘价 + 布林带（占比4）
    下图：累积利润柱状图（占比1）
    中轨虚线 + 不重叠 + 专业清晰
    """
    import matplotlib.pyplot as plt
    from matplotlib.dates import DateFormatter

    plt.rcParams['font.sans-serif'] = ['SimHei']
    plt.rcParams['axes.unicode_minus'] = False
    plt.rcParams['axes.facecolor'] = '#f8f9fa'
    plt.rcParams['figure.facecolor'] = 'white'

    # ====================== 关键：设置 4:1 比例 ======================
    fig, (ax1, ax2) = plt.subplots(
        2, 1,
        figsize=(18, 12),
        sharex=True,
        gridspec_kw={'height_ratios': [4, 1]}  # 👈 这里固定 4:1
    )
    fig.suptitle("布林通道定投策略 - 整体表现图", fontsize=16, fontweight='bold', y=0.96)

    # ====================== 上图：价格 + 布林带 ======================
    ax1.plot(df_result["DATE"], df_result["CLOSE"],
             color="#2980b9", linewidth=2.5, label="收盘价", zorder=5)

    ax1.plot(df_result["DATE"], df_result["BOLL_UPPER"],
             color="#e74c3c", linewidth=1.2, alpha=0.75, label="布林上轨", zorder=2)

    ax1.plot(df_result["DATE"], df_result["BOLL_MIDDLE"],
             color="#7f8c8d", linewidth=1.5, linestyle='--', alpha=0.85, label="布林中轨", zorder=3)

    ax1.plot(df_result["DATE"], df_result["BOLL_LOWER"],
             color="#2ecc71", linewidth=1.2, alpha=0.75, label="布林下轨", zorder=2)

    ax1.fill_between(df_result["DATE"], df_result["BOLL_LOWER"], df_result["BOLL_UPPER"],
                     color="#bdc3c7", alpha=0.1, zorder=1)

    ax1.set_ylabel("价格", fontsize=13)
    ax1.grid(alpha=0.2, linestyle=':')
    ax1.legend(loc="upper left", fontsize=11)

    # ---------------------- 买卖点标记 ----------------------
    buy_actions = df_result[df_result["ACTION"].str.contains("buy", na=False)]
    sell_part = df_result[df_result["ACTION"].str.contains("sell", na=False) & ~df_result["ACTION"].isin(["sell_all"])]
    sell_all = df_result[df_result["ACTION"] == "sell_all"]
    restart = df_result[df_result["ACTION"] == "restart"]

    if not buy_actions.empty:
        ax1.scatter(buy_actions["DATE"], buy_actions["CLOSE"],
                    color="#e74c3c", s=55, marker="^", zorder=7)
    if not sell_part.empty:
        ax1.scatter(sell_part["DATE"], sell_part["CLOSE"],
                    color="#27ae60", s=45, marker="v", zorder=7)
    if not sell_all.empty:
        ax1.scatter(sell_all["DATE"], sell_all["CLOSE"],
                    color="#c0392b", s=70, marker="X", zorder=8)
    if not restart.empty:
        ax1.scatter(restart["DATE"], restart["CLOSE"],
                    color="#f39c12", s=50, marker="o", zorder=6)

    # ====================== 下图：利润柱状图（小而精） ======================
    profit = df_result["PROFIT"]
    dates = df_result["DATE"]
    colors = ["#2ecc71" if v >= 0 else "#e74c3c" for v in profit]

    ax2.bar(dates, profit, color=colors, alpha=0.75, width=2, label="累积利润")
    ax2.axhline(0, color="black", linewidth=1, alpha=0.7)
    ax2.set_ylabel("利润", fontsize=12)
    ax2.legend(loc="upper left", fontsize=10)
    ax2.grid(alpha=0.2, linestyle=':')

    # 日期格式
    ax2.xaxis.set_major_formatter(DateFormatter('%Y-%m'))
    ax2.xaxis.set_major_locator(plt.MaxNLocator(16))
    plt.xticks(rotation=45)

    plt.tight_layout()
    plt.savefig("布林定投_4比1比例最终图.png", dpi=300, bbox_inches="tight")
    plt.show()

# 调用画图函数（可选）
plot_periods_comparison(period_summary_list, results_df)
plot_overall_strategy_performance(results_df)