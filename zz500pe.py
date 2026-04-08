import numpy as np
import pandas as pd
from datetime import datetime,timedelta
import Fixed_Date_Investment.AIP_Fixed_Date as AIP_Fixed_Date
import Fixed_Date_Investment.General_Function as General_Function
import matplotlib.pyplot as plt
from matplotlib.dates import DateFormatter
from scipy.optimize import newton

# ==========================================
# 【PE 估值定投策略：核心函数】
# ==========================================

def calculate_xirr(cash_flows, dates):
    """计算XIRR（年化内部收益率）"""
    if not cash_flows or not dates:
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
        return xirr
    except RuntimeError:
        return 0.0



def pe_invest_backtest(
        df,
        start_date,
        end_date,
        invest_dates,
        date_col='DATE',
        price_col='CLOSE',
        pe_col='PE'
):
    # 修复：重置索引，让DATE成为列
    df = df.reset_index()
    # 修复：统一日期格式
    invest_dates = pd.to_datetime(invest_dates).tolist()

    # 2. 策略变量初始化
    total_invest = 0.0
    cash = 0.0
    shares = 0.0
    is_stopped = False # 是否清仓停止
    records = []  
    # 阶段跟踪变量
    period_count = 0 # 阶段计数器
    period_records = [] # 存储每个阶段的记录
    period_cash_flows = [] # 阶段现金流（用于XIRR）
    period_cash_flow_dates = [] # 阶段现金流日期
    daily_cash_flow = 0.0 
    period_invest = 0.0 # 当前阶段投入金额
    period_stock_value = 0.0 # 当前阶段股票市值
    period_cash_balance = 0.0 # 当前阶段现金余额

    
    # 3. 逐日回测
    for idx,row in df.iterrows():
        date = row[date_col]
        pe = row[pe_col]
        price = row[price_col]
        action = 'hold'

        # 再入场机制：清仓后，PE 回到 12 以下重启定投
        if is_stopped and pe <= 23:
            is_stopped = False
            action = 'restart'
            period_invest = 0.0
            period_stock_value = 0.0
            period_cash_balance = 0.0
        
        # 仅在定投日执行交易
        if date in invest_dates and not is_stopped:
            daily_cash_flow = 0.0
            # 买入档位
            if pe <= 20:
                buy = 2000
                shares += buy / price
                total_invest += buy
                period_invest += buy
                action = 'buy_2000'
                period_cash_flows.append(-buy)
                period_cash_flow_dates.append(date)
                daily_cash_flow -= buy

            elif pe <= 26:
                buy = 1000
                shares += buy / price
                total_invest += buy
                period_invest += buy
                action = 'buy_1000'
                period_cash_flows.append(-buy)
                period_cash_flow_dates.append(date)
                daily_cash_flow -= buy
            
            elif pe <=32:
                buy = 500
                shares += buy / price
                total_invest += buy
                period_invest += buy
                action = 'buy_500'
                period_cash_flows.append(-buy)
                period_cash_flow_dates.append(date)
                daily_cash_flow -= buy
            
            # 卖出档位
            elif pe <= 38:
                if shares > 0:
                    sell_share = shares * (1/3)
                    sell_amount = sell_share * price
                    cash += sell_amount
                    period_cash_balance += sell_amount
                    shares -= sell_share
                    action = 'sell_1/3'
                    period_cash_flows.append(sell_amount)
                    period_cash_flow_dates.append(date)
                    daily_cash_flow += sell_amount

            elif pe <= 44:
                if shares > 0:
                    sell_share = shares * (1/3)
                    sell_amount = sell_share * price
                    cash += sell_amount
                    period_cash_balance += sell_amount
                    shares -= sell_share
                    action = 'sell_2/3 * 1/3'
                    period_cash_flows.append(sell_amount)
                    period_cash_flow_dates.append(date)
                    daily_cash_flow += sell_amount
            
            # 全部卖出
            else:
                if shares > 0:
                    sell_amount = shares * price
                    cash += sell_amount
                    period_cash_balance += sell_amount
                    shares = 0
                    period_cash_flows.append(sell_amount)
                    period_cash_flow_dates.append(date)
                    daily_cash_flow += sell_amount

                is_stopped = True
                action = 'sell_all'
                # 阶段结束，计算该阶段指标
                period_count += 1
                period_assets = period_cash_balance + (shares * price)
                period_profit = period_assets - period_invest
                period_records.append({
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

                # 重置阶段现金流
                period_cash_flows = []
                period_cash_flow_dates = []
                period_invest = 0.0
                period_stock_value = 0.0
                period_cash_balance = 0.0
        else:
            daily_cash_flow = 0.0

        if not is_stopped:
            period_stock_value = shares * price

        # 真实市值计算（现金+持仓）        
        stock_value = shares * price           
        total_assets = cash + stock_value
        profit = total_assets - total_invest

        records.append({
            "DATE": date,
            "CLOSE": price,
            "PE": pe,
            "ACTION": action,
            "TOTAL_INVEST": total_invest,
            "SHARES": shares,
            "STOCK_VALUE": stock_value,
            "TOTAL_ASSETS": total_assets,
            "PROFIT": profit,
            "IS_STOPPED": is_stopped,
            "CASH_FLOW": daily_cash_flow
        })


    # 处理未清仓的最后一个阶段（如果有）
    if period_cash_flows:
        period_count += 1
        period_assets = period_cash_balance + (shares * df[price_col].iloc[-1]) # 计算当前持仓价值
        period_profit = period_assets - period_invest
        # 最后资产作为最终现金流
        period_cash_flows.append(period_assets)
        period_cash_flow_dates.append(df[date_col].iloc[-1])
        period_records.append({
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
    # 计算每个阶段的XIRR和CAGR
    period_summary_list = []
    for period in period_records:
        # 计算XIRR
        xirr = calculate_xirr(period["cash_flows"], period["cash_flow_dates"])
        xirr_pct =round(xirr * 100, 2) if xirr else None

        # 计算CAGR
        period_start = period["start_date"]
        period_end = period["end_date"]
        period_invest = period["period_invest"]
        period_assets = period["period_assets"]

        # 计算年数
        years = (period_end - period_start).days / 365
        if period_invest > 0 and years > 0:
            cagr = (period_assets / period_invest) ** (1 / years) - 1
        else:
            cagr = 0.0
        cagr_pct = round(cagr * 100, 2)

        period_profit = round(period["period_profit"], 2)

        period_summary = {
            "投资期":period["period"],
            "开始日期": period_start.strftime("%Y-%m-%d"),
            "结束日期": period_end.strftime("%Y-%m-%d"),
            "阶段投入": round(period_invest, 2),
            "阶段资产": round(period_assets, 2),
            "阶段利润": period_profit,
            "阶段CAGR(%)": cagr_pct,
            "阶段XIRR(%)": xirr_pct,
        }
        period_summary_list.append(period_summary)

    # 计算整体周期指标
    results_df = pd.DataFrame(records)
    total_invest = results_df["TOTAL_INVEST"].iloc[-1] if not results_df.empty else 0.0
    total_assets = results_df["TOTAL_ASSETS"].iloc[-1] if not results_df.empty else 0.0
    total_profit = round(total_assets - total_invest, 2)

    # 整体CAGR计算
    overall_cagr = General_Function.calculate_cagr(start_date, end_date, total_invest, total_assets)
    overall_cagr_pct = round(overall_cagr * 100, 2)

    # 整体XIRR计算（整合所有阶段现金流）
    all_cash_flows = []
    all_cash_flow_dates = []
    for period in period_records:
        all_cash_flows.extend(period["cash_flows"])
        all_cash_flow_dates.extend(period["cash_flow_dates"])
    overall_xirr = calculate_xirr(all_cash_flows, all_cash_flow_dates)
    overall_xirr_pct = round(overall_xirr * 100, 2) if overall_xirr else 0.0

    # 整体汇总
    overall_summary = {
        "策略名称": "PE_valuation_invest",
        "开始日期": start_date,
        "结束日期": end_date,
        "总观测天数": len(invest_dates),
        "累计投入": round(total_invest, 2),
        "累积份额": round(shares, 4),
        "累积现金": round(cash, 2),
        "累积资产": round(total_assets, 2),
        "累积利润": total_profit,
        "买入次数": results_df["ACTION"].value_counts().get("buy_2000", 0) + results_df["ACTION"].value_counts().get("buy_1000", 0)+ results_df["ACTION"].value_counts().get("buy_500", 0),
        "清仓次数": results_df["ACTION"].value_counts().get("sell_all", 0),
        "全周期CAGR(%)": overall_cagr_pct,
        "全周期XIRR(%)": overall_xirr_pct
    }
    
    print("=" * 80)
    print("【各阶段详细统计】")
    print("=" * 80)
    for period in period_summary_list:
        print(f"""
        投资期：{period['投资期']}:
        时间范围：{period['开始日期']} 至 {period['结束日期']}
        阶段投入：{period['阶段投入']:>14,.2f}
        阶段资产：{period['阶段资产']:>14,.2f}
        阶段利润：{period['阶段利润']:>14,.2f}
        阶段CAGR(%)：{period['阶段CAGR(%)']:>11.2f}%
        阶段XIRR(%)：{period['阶段XIRR(%)']:>11.2f}%
        """)
    print("=" * 80)
    print("【整体投资周期统计】")
    print("=" * 80)
    for k,v in overall_summary.items():
        print(f"{k}: {v}")

    return results_df, period_summary_list, overall_summary
    
start_date = '2014-01-01'
end_date = '2025-12-31'
df = pd.read_excel('D:/Strategy/Periods/zz500.xlsx')
df = General_Function.filter_data_by_date(df, start_date, end_date, date_col='DATE')
invest_dates = AIP_Fixed_Date.generate_invest_dates(df, invest_type='monthly', fixed_day=12)
results, period_summary_list, overall_summary = pe_invest_backtest(df, start_date, end_date, invest_dates)
results.to_excel('D:\\Strategy\\Periods\\zz500_pe_invest_results.xlsx', index=False)

# ==============================
# 画图：收益曲线 + 收盘价 + 买卖点
# ==============================

def plot_periods_comparison(period_summary_list, df_result):
    """
    绘制各投资阶段对比图：
    - 子图1：阶段时间长度对比
    - 子图2：阶段投入/利润/资产对比
    - 子图3：阶段CAGR/XIRR收益率对比（修复柱子位置偏移）
    - 子图4：阶段收盘价涨跌幅度
    """
    plt.rcParams['font.sans-serif'] = ['SimHei']
    plt.rcParams['axes.unicode_minus'] = False
    fig, ((ax1, ax2), (ax3, ax4)) = plt.subplots(2, 2, figsize=(20, 12))
    fig.suptitle("PE估值定投各阶段对比分析", fontsize=14, y=0.98)  

    # 提取阶段基础数据
    periods = [p["投资期"] for p in period_summary_list]
    start_dates = [datetime.strptime(p["开始日期"], "%Y-%m-%d") for p in period_summary_list]
    end_dates = [datetime.strptime(p["结束日期"], "%Y-%m-%d") for p in period_summary_list]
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

    # ---------------------- 子图3：阶段收益率对比（核心修复） ----------------------
    bar_width = 0.18  # 单根柱子宽度，确保同阶段两个柱子不重叠
    x_pos = np.arange(len(periods))  # 每个阶段的基准横坐标
    
    # 同一阶段的CAGR和XIRR分别向左右偏移，对齐基准横坐标
    bars_cagr = ax3.bar(x_pos - bar_width/2, period_cagr, width=bar_width, 
            label="CAGR(%)", color="#1f77b4", alpha=0.8)
    bars_xirr = ax3.bar(x_pos + bar_width/2, period_xirr, width=bar_width, 
            label="XIRR(%)", color="#ff7f0e", alpha=0.8)
    
    # 关键：刻度与基准横坐标完全对齐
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
    df_result["DATE"] = pd.to_datetime(df_result["DATE"])  # 确保日期格式统一
    for i, period in enumerate(period_summary_list):
        start_dt = datetime.strptime(period["开始日期"], "%Y-%m-%d")
        end_dt = datetime.strptime(period["结束日期"], "%Y-%m-%d")
        # 筛选该阶段的收盘价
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
    ax4.set_xticklabels([f"{i+1}" for i in range(len(periods))])  # 横坐标显示1、2、3、4...
    bars_change = ax4.bar(x, close_changes, color=["green" if x > 0 else "red" for x in close_changes], alpha=0.8)
    ax4.set_title("各阶段收盘价涨跌幅", fontsize=10)
    ax4.set_ylabel("涨跌幅（%）")
    ax4.grid(alpha=0.3, axis='y')
    ax4.axhline(y=0, color="black", linestyle="-", linewidth=1)
    for i, v in enumerate(close_changes):
        ax4.text(x[i], v + (1 if v > 0 else -1), f"{v:.1f}%", ha='center', fontsize=10)

    plt.tight_layout()
    plt.savefig("PE定投_各阶段对比分析.png", dpi=300, bbox_inches='tight')
    plt.show()

def plot_overall_strategy_performance(df_result):
    """
    绘制整体策略表现图：
    - 左轴：收盘价 + 交易动作标记（买入/减仓/清仓/重启）
    - 右轴：累积利润 + 阶段投入资金（清仓后投入重置为0）
    """
    # 全局样式设置
    plt.rcParams['font.sans-serif'] = ['SimHei']
    plt.rcParams['axes.unicode_minus'] = False
    plt.rcParams['axes.facecolor'] = '#f8f9fa'  # 浅灰背景更柔和
    plt.rcParams['figure.facecolor'] = 'white'
    
    fig, ax1 = plt.subplots(figsize=(18, 10))

    # ---------------------- 左轴：收盘价 + 交易动作 ----------------------
    # 绘制收盘价（调整颜色为更柔和的蓝色）
    ax1.plot(df_result["DATE"], df_result["CLOSE"], 
             color="#3498db", linewidth=1.8, label="中证500收盘价", zorder=2, alpha=0.9)
    ax1.set_ylabel("收盘价", fontsize=12, color="#2980b9")
    ax1.tick_params(axis='y', labelcolor="#2980b9", labelsize=10)
    ax1.grid(alpha=0.2, axis='y', color='#dddddd')  # 更浅的网格线
    ax1.set_facecolor('#f8f9fa')

    # 标记交易动作（过滤hold）
    buy_actions = df_result[df_result["ACTION"].str.contains("buy")]
    sell_part = df_result[df_result["ACTION"].str.contains("sell") & ~df_result["ACTION"].str.contains("sell_all")]
    sell_all = df_result[df_result["ACTION"] == "sell_all"]
    restart = df_result[df_result["ACTION"] == "restart"]

    # 买入标记（缩小尺寸，调整颜色饱和度）
    if not buy_actions.empty:
        ax1.scatter(buy_actions["DATE"], buy_actions["CLOSE"], 
                    color="#e74c3c", s=40, marker="^", label="买入", zorder=5, alpha=0.85)
    # 减仓标记（缩小尺寸，调整颜色饱和度）
    if not sell_part.empty:
        ax1.scatter(sell_part["DATE"], sell_part["CLOSE"], 
                    color="#27ae60", s=40, marker="v", label="减仓", zorder=5, alpha=0.85)
    # 清仓标记（缩小尺寸，调整颜色饱和度）
    if not sell_all.empty:
        ax1.scatter(sell_all["DATE"], sell_all["CLOSE"], 
                    color="#34495e", s=50, marker="X", label="清仓", zorder=5, alpha=0.9)
    # 重启标记（缩小尺寸，调整颜色饱和度）
    if not restart.empty:
        ax1.scatter(restart["DATE"], restart["CLOSE"], 
                    color="#f39c12", s=40, marker="o", label="重启定投", zorder=5, alpha=0.85)

    # ---------------------- 右轴：累积利润 + 阶段投入 ----------------------
    ax2 = ax1.twinx()
    
    # 计算阶段投入（清仓后重置为0）
    df_result["STAGE_INVEST"] = 0.0
    stage_invest = 0.0
    for idx, row in df_result.iterrows():
        if row["ACTION"] == "sell_all":
            stage_invest = 0.0
        # 买入时累加阶段投入
        if "buy" in row["ACTION"]:
            if row["ACTION"] == "buy_2000":
                stage_invest += 2000
            elif row["ACTION"] == "buy_1000":
                stage_invest += 1000
            elif row["ACTION"] == "buy_500":
                stage_invest += 500
        df_result.loc[idx, "STAGE_INVEST"] = stage_invest

    # 绘制累积利润（调整颜色为更柔和的橙色）
    ax2.plot(df_result["DATE"], df_result["PROFIT"], 
             color="#e67e22", linewidth=2, label="累积利润", zorder=3, alpha=0.9)
    # 绘制阶段投入资金（淡化处理：降低线宽、增加透明度、调整颜色和线型）
    ax2.plot(df_result["DATE"], df_result["STAGE_INVEST"], 
             color="#6dad8a", linewidth=1.2, linestyle=":", label="阶段投入资金", zorder=3, alpha=0.8)
    
    ax2.set_ylabel("金额（元）", fontsize=12, color="#6dad8a")
    ax2.tick_params(axis='y', labelcolor="#6dad8a", labelsize=10)
    ax2.axhline(y=0, color="#6dad8a", linestyle=":", linewidth=1.2, alpha=0.8)  # 盈亏线（同步淡化）

    # ---------------------- 图表样式 ----------------------
    # X轴日期格式化（调整字体大小）
    ax1.xaxis.set_major_formatter(DateFormatter("%Y-%m"))
    ax1.tick_params(axis='x', labelsize=10, rotation=45)  # X轴标签旋转45度，避免重叠
    
    # 标题样式优化
    plt.title("PE估值定投策略整体表现", fontsize=16, y=1.02, fontweight='bold', color="#2c3e50")
    
    # 合并双轴图例（优化样式）
    lines1, labels1 = ax1.get_legend_handles_labels()
    lines2, labels2 = ax2.get_legend_handles_labels()
    ax1.legend(lines1 + lines2, labels1 + labels2, 
               loc="upper left", bbox_to_anchor=(0.02, 0.98), 
               fontsize=10, framealpha=0.9, facecolor='white', edgecolor='#e0e0e0')
    
    # 调整布局和保存
    plt.tight_layout()
    plt.savefig("PE定投_整体表现.png", dpi=300, bbox_inches='tight', facecolor='white')
    plt.show()

plot_overall_strategy_performance(results)
plot_periods_comparison(period_summary_list, results) 