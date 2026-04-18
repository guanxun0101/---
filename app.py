import streamlit as st
import pandas as pd
import requests
import urllib3
import matplotlib.pyplot as plt

# --- 解決 Matplotlib 中文亂碼問題 ---
plt.rcParams['font.sans-serif'] = ['Microsoft JhengHei'] # 設定字體為微軟正黑體 (Windows 適用)
plt.rcParams['axes.unicode_minus'] = False # 確保負號正常顯示

# 隱藏不安全連線的警告提示
urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

# 設置網頁的標題與版面寬度
st.set_page_config(page_title="台灣天氣觀測儀表板", layout="wide")

# 【關鍵防禦】使用快取機制，設定資料保留 1 小時 (3600秒)
@st.cache_data(ttl=3600)
def fetch_weather_data(api_key):
    url = f"https://opendata.cwa.gov.tw/api/v1/rest/datastore/F-C0032-001?Authorization={api_key}"
    try:
        response = requests.get(url, verify=False)
        response.raise_for_status()
        data = response.json()
    except requests.exceptions.RequestException as e:
        st.error(f"API 請求失敗: {e}")
        return None

    weather_list = []
    locations = data['records']['location']
    for loc in locations:
        location_name = loc['locationName']
        elements = loc['weatherElement']
        time_slots = elements[0]['time']
        
        for i in range(len(time_slots)):
            row_data = {
                '縣市': location_name,
                '開始時間': time_slots[i]['startTime'],
                '結束時間': time_slots[i]['endTime']
            }
            for element in elements:
                element_name = element['elementName']
                parameter_value = element['time'][i]['parameter']['parameterName']
                row_data[element_name] = parameter_value
            weather_list.append(row_data)

    df = pd.DataFrame(weather_list)
    df = df.rename(columns={
        'Wx': '天氣現象', 'PoP': '降雨機率(%)',
        'MinT': '最低溫(°C)', 'CI': '舒適度', 'MaxT': '最高溫(°C)'
    })
    
    # 將需要畫圖的欄位轉換為數值型態
    df['降雨機率(%)'] = pd.to_numeric(df['降雨機率(%)'])
    df['最低溫(°C)'] = pd.to_numeric(df['最低溫(°C)'])
    df['最高溫(°C)'] = pd.to_numeric(df['最高溫(°C)'])
    
    return df

st.title("台灣天氣預報")

API_KEY = "CWA-A67EFEC0-02FA-4481-A0E6-E9C0CC81048F" 
df = fetch_weather_data(API_KEY)

if df is not None:
    st.sidebar.header("儀表板設定")
    
    # 萃取所有不重複的縣市名單，放入下拉選單
    city_list = df['縣市'].unique()
    selected_city = st.sidebar.selectbox("選擇觀測縣市", city_list)

    # 核心連動邏輯：根據使用者選擇的縣市，過濾出專屬的資料表
    filtered_df = df[df['縣市'] == selected_city]

    st.subheader(f"📍 {selected_city} - 預報數據檢視")
    
    # 1. 為了讓版面更簡潔，複製一份資料來顯示，並移除重複的「縣市」欄位
    display_df = filtered_df.drop(columns=['縣市']).copy()
    
    # 2. 簡化時間顯示格式 (把又臭又長的 "2026-04-16 18:00:00" 變成 "04/16 18:00")
    display_df['開始時間'] = pd.to_datetime(display_df['開始時間']).dt.strftime('%m/%d %H:%M')
    display_df['結束時間'] = pd.to_datetime(display_df['結束時間']).dt.strftime('%m/%d %H:%M')
    
    # 3. 使用 Streamlit 進階的 column_config 來美化欄位
    st.dataframe(
        display_df,
        use_container_width=True,
        hide_index=True,  # 隱藏最左邊醜醜的 0, 1, 2 索引
        column_config={
            "降雨機率(%)": st.column_config.ProgressColumn(
                "降雨機率 (%)",  # 顯示名稱
                help="降雨的百分比",
                format="%d %%",
                min_value=0,
                max_value=100,
            ),
            "最高溫(°C)": st.column_config.NumberColumn(
                "最高溫 (°C)",
                format="%d °C"
            ),
            "最低溫(°C)": st.column_config.NumberColumn(
                "最低溫 (°C)",
                format="%d °C"
            ),
            "天氣現象": st.column_config.TextColumn(
                "天氣現象",
                width="medium"
            )
        }
    )
    
# === 進階視覺化：雙 Y 軸綜合趨勢圖 ===
    
    st.markdown("---")
    st.subheader("📊 溫度與降雨機率綜合趨勢圖")
    
    import matplotlib.pyplot as plt
    
    fig, ax1 = plt.subplots(figsize=(10, 5))
    
    x_time = filtered_df['開始時間'].str[5:16] 
    y_max_temp = filtered_df['最高溫(°C)']
    y_min_temp = filtered_df['最低溫(°C)']
    y_pop = filtered_df['降雨機率(%)']
    
    # --- 繪製左軸：溫度 (折線圖) ---
    ax1.plot(x_time, y_max_temp, marker='o', color='crimson', label='最高溫', linewidth=1.5)
    ax1.plot(x_time, y_min_temp, marker='o', color='royalblue', label='最低溫', linewidth=1.5)
    ax1.set_xlabel("預報時間", fontsize=12)
    ax1.set_ylabel("溫度 (°C)", fontsize=12)
    
    # --- 繪製右軸：降雨機率 (長條圖) ---
    # 使用 twinx() 產生一個共用 X 軸、但獨立 Y 軸的新物件 ax2
    ax2 = ax1.twinx()
    
    # 畫成長條圖，並設定透明度(alpha)避免遮擋到後方的溫度折線
    ax2.bar(x_time, y_pop, color='skyblue', alpha=0.4, label='降雨機率', width=0.4)
    ax2.set_ylabel("降雨機率 (%)", fontsize=12)
    ax2.set_ylim(0, 100) # 降雨機率的範圍固定在 0 到 100
    
    # 設定圖表標題與 X 軸文字傾斜
    plt.title(f"{selected_city} 未來 36 小時綜合預報", fontsize=16)
    ax1.tick_params(axis='x', rotation=15)
    
    # --- 處理圖例 (Legend) ---
    # 因為有兩個軸，我們需要把兩個圖例合併在一起顯示
    lines_1, labels_1 = ax1.get_legend_handles_labels()
    lines_2, labels_2 = ax2.get_legend_handles_labels()
    ax1.legend(lines_1 + lines_2, labels_1 + labels_2, loc='upper left')
    
# --- 佈局優化階段：多維度資訊整合 ---
    
    col1, col2 = st.columns([3, 1])
    
    with col1:
        st.pyplot(fig, use_container_width=True) 
        
    with col2:
        st.markdown("### 📌 近期預報指標")
        
        # 提取未來第一個時段 (即最接近現在) 的資料
        current_wx = filtered_df['天氣現象'].iloc[0]
        current_ci = filtered_df['舒適度'].iloc[0]
        current_pop = filtered_df['降雨機率(%)'].iloc[0]
        
        # 使用 Streamlit 的資訊方塊元件，讓文字資料更具視覺焦點
        st.info(f"**天氣現象**：{current_wx}")
        st.success(f"**體感舒適度**：{current_ci}")
        
        st.markdown("---")
        
        # 保留數值型指標
        st.metric(label="近期降雨機率", value=f"{current_pop} %")
        st.metric(label="預報最高溫", value=f"{y_max_temp.max()} °C")
        st.metric(label="預報最低溫", value=f"{y_min_temp.min()} °C")

# 在圖表與指標下方，展開完整的 Pandas 資料表
    st.markdown("---")
    st.subheader("📅 未來 36 小時詳細預報數據")
    
    # 1. 複製一份資料來顯示，並移除重複的「縣市」欄位
    display_df = filtered_df.drop(columns=['縣市']).copy()
    
    # 2. 簡化時間顯示格式
    display_df['開始時間'] = pd.to_datetime(display_df['開始時間']).dt.strftime('%m/%d %H:%M')
    display_df['結束時間'] = pd.to_datetime(display_df['結束時間']).dt.strftime('%m/%d %H:%M')
    
    # 3. 使用 column_config 繪製進度條並隱藏 index
    st.dataframe(
        display_df,
        use_container_width=True,
        hide_index=True,
        column_config={
            "降雨機率(%)": st.column_config.ProgressColumn(
                "降雨機率 (%)",
                help="降雨的百分比",
                format="%d %%",
                min_value=0,
                max_value=100,
            ),
            "最高溫(°C)": st.column_config.NumberColumn(
                "最高溫 (°C)",
                format="%d °C"
            ),
            "最低溫(°C)": st.column_config.NumberColumn(
                "最低溫 (°C)",
                format="%d °C"
            ),
            "天氣現象": st.column_config.TextColumn(
                "天氣現象",
                width="medium"
            )
        }
    )


    st.markdown("---")
    st.subheader("💡 智慧生活管家建議")
    
    adv_col1, adv_col2 = st.columns(2)
    
    with adv_col1:
        st.markdown("#### ☔ 帶傘指數")
        if current_pop >= 60:
            st.error("強烈建議帶傘！降雨機率偏高，小心淋濕。")
        elif current_pop >= 30:
            st.warning("天氣不穩定，建議隨身攜帶摺疊傘備用。")
        else:
            st.success("降雨機率低，可以放心出門！")

    with adv_col2:
        st.markdown("#### 👕 穿搭建議")
        current_max_t = y_max_temp.iloc[0]
        current_min_t = y_min_temp.iloc[0]
        
        if current_min_t <= 18:
            st.info("天氣偏涼，建議穿著長袖並攜帶保暖外套。")
        elif current_max_t >= 30:
            st.error("天氣炎熱，建議穿著透氣短袖，並注意防曬！")
        else:
            st.success("氣溫舒適宜人，洋蔥式穿搭最棒。")