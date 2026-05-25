import streamlit as st
import pandas as pd
import time
import re
import math
import requests
import urllib.parse
from selenium import webdriver
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.chrome.service import Service
from webdriver_manager.chrome import ChromeDriverManager
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC

# --- CẤU HÌNH TRANG ---
st.set_page_config(page_title="GMap Scraper Pro", layout="wide", page_icon="📍")

def calculate_distance(lat1, lon1, lat2, lon2):
    R = 6371.0 
    lat1, lon1, lat2, lon2 = map(math.radians, [lat1, lon1, lat2, lon2])
    dlat = lat2 - lat1
    dlon = lon2 - lon1
    a = math.sin(dlat / 2)**2 + math.cos(lat1) * math.cos(lat2) * math.sin(dlon / 2)**2
    c = 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))
    return R * c

def extract_coords_from_url(url):
    match = re.search(r'@(-?\d+\.\d+),(-?\d+\.\d+)', url)
    if match: return float(match.group(1)), float(match.group(2))
    return None, None

@st.cache_data
def get_auto_location():
    try:
        res = requests.get("http://ip-api.com/json/").json()
        if res['status'] == 'success': return f"{res['lat']}, {res['lon']}"
    except: pass
    return ""

if 'scraping' not in st.session_state: st.session_state['scraping'] = False
if 'results' not in st.session_state: st.session_state['results'] = []

st.markdown("""
    <style>
    :root { --primary-green: #10b981; --dark-green: #059669; }
    
    .stApp { background-color: #f3f4f6 !important; color: #1f2937 !important; }
    p, span, div, label, h1, h2, h3, h4, h5, h6 { color: #1f2937 !important; }
    input, .stSelectbox div[data-baseweb="select"], .stNumberInput input { color: #111827 !important; background-color: #ffffff !important; border: 1px solid #cbd5e1 !important; }
    .main-title { text-align: center; color: var(--dark-green) !important; font-weight: 800; font-size: 2.5rem; }
    .sub-title { text-align: center; color: #4b5563 !important; font-size: 1rem; margin-bottom: 20px; }
    button[kind="primary"] { background: linear-gradient(135deg, var(--primary-green), var(--dark-green)); color: white !important; border-radius: 8px; width: 100%; font-weight: bold;}
    button[kind="secondary"] { background-color: white !important; color: #ef4444 !important; border: 2px solid #ef4444 !important; border-radius: 8px; width: 100%; font-weight: bold;}
    
    /* --- Bắt con trỏ chuột hiện hình --- */
    input, textarea {
        caret-color: #059669 !important; 
    }
    
    /* --- Fix thanh công cụ của bảng --- */
    [data-testid="stElementToolbar"] {
        background-color: #ffffff !important; 
        border: 1px solid #10b981 !important;
        border-radius: 8px !important;
        box-shadow: 0 2px 5px rgba(0,0,0,0.2) !important;
        opacity: 1 !important; 
    }
    [data-testid="stElementToolbar"] button svg {
        color: #059669 !important; 
        stroke: #059669 !important;
    }
    [data-testid="stElementToolbar"] button:hover {
        background-color: #f3f4f6 !important;
    }
    </style>
""", unsafe_allow_html=True)

# ==========================================
# GIAO DIỆN CHÍNH
# ==========================================
st.markdown('<div class="main-title">📍 Trình Quét Dữ Liệu Bản Đồ Pro</div>', unsafe_allow_html=True)
st.markdown('<div class="sub-title">Trích xuất thông tin tự động & chính xác trong phạm vi lựa chọn</div>', unsafe_allow_html=True)

keyword = st.text_input("🔍 Từ khóa tìm kiếm trên Google Maps:", placeholder="VD: Bún mọc, Quán ốc, Cửa hàng sửa xe...", key="search_kw")

col_loc, col_filter = st.columns(2)

with col_loc:
    st.markdown("### 📍 Thiết lập Vị trí")
    location_mode = st.radio("Phương thức vị trí gốc:", ["Nhập địa chỉ cụ thể", "Tự động lấy vị trí hiện tại (Tọa độ)"], horizontal=True, key="loc_mode")
    
    search_location_str = ""
    radius = st.slider("Phạm vi quét xung quanh vị trí gốc (km):", 0.5, 30.0, 1.0, step=0.5, key="radius_slider")
    
    if location_mode == "Nhập địa chỉ cụ thể":
        search_location_str = st.text_input("Nhập chính xác địa chỉ của bạn:", placeholder="VD: bãi tắm phương đông, vân đồn, quảng ninh", key="text_address_input")
    else:
        auto_coords = get_auto_location()
        coords_input = st.text_input("Tọa độ GPS hiện tại (Vĩ độ, Kinh độ):", value=auto_coords, key="gps_coords_input")
        search_location_str = coords_input.strip()

with col_filter:
    st.markdown("### ⚙️ Bộ lọc dữ liệu")
    col_cb1, col_cb2 = st.columns(2)
    with col_cb1: f_phone = st.checkbox("📞 Chỉ lấy CÓ Số điện thoại", value=False, key="f_phone")
    with col_cb2: f_web = st.checkbox("🌐 Chỉ lấy CÓ Website", value=False, key="f_web") 
    
    col_f1, col_f2, col_f3 = st.columns(3)
    with col_f1: min_rating = st.number_input("⭐ Điểm (>=):", 0.0, 5.0, 0.0, step=0.1, key="f_rating")
    with col_f2: min_reviews = st.number_input("📝 Reviews (>=):", 0, value=0, key="f_reviews")
    with col_f3: price_filter = st.selectbox("💰 Mức giá:", ["Tất cả", "Giá rẻ (₫)", "Vừa phải (₫₫)", "Cao cấp (₫₫₫)", "Sang trọng (₫₫₫₫)"], key="f_price")
    
    max_results = st.number_input("🎯 Giới hạn lấy tối đa bao nhiêu kết quả:", min_value=1, max_value=2000, value=50, step=10, key="f_max_res")

st.write("---")
btn_run, btn_stop, _ = st.columns([1, 1, 3])
with btn_run:
    if st.button("▶️ BẮT ĐẦU QUÉT", type="primary", key="start_scan"):
        if keyword and search_location_str:
            st.session_state['scraping'] = True
            st.session_state['results'] = []
        else: st.warning("⚠️ Vui lòng điền từ khóa và thông tin vị trí hợp lệ trước khi quét!")
with btn_stop:
    if st.button("⏹️ DỪNG TIẾN TRÌNH", type="secondary", key="stop_scan"):
        st.session_state['scraping'] = False

# ==========================================
# LOGIC XỬ LÝ QUÉT BẰNG SELENIUM
# ==========================================
progress_status = st.empty()
debug_status = st.empty()
table_placeholder = st.empty()

if st.session_state['scraping']:
    progress_status.info("⚙️ Hệ thống đang khởi động Chrome... Vui lòng không tắt trình duyệt.")
    
    options = Options()
    # 1. Ép chạy ngầm bắt buộc để chạy được trên Server
    options.add_argument("--headless=new") 
    options.add_argument("--window-size=1920,1080") 
    options.add_argument("--disable-gpu")
    options.add_argument("--no-sandbox")
    options.add_argument("--disable-dev-shm-usage") 
    options.add_argument("--mute-audio")
    options.add_argument("--lang=vi-VN") 
    
    # 2. Cấu hình chống chặn nâng cao
    options.add_argument("--disable-blink-features=AutomationControlled")
    options.add_experimental_option("excludeSwitches", ["enable-automation"])
    options.add_experimental_option('useAutomationExtension', False)
    options.add_argument("user-agent=Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36")
    
    # 3. Tự động chuyển đổi môi trường Server Linux hoặc Máy Local của mày
    try:
        service = Service("/usr/bin/chromedriver")
        options.binary_location = "/usr/bin/chromium"
        driver = webdriver.Chrome(service=service, options=options)
    except:
        driver = webdriver.Chrome(service=Service(ChromeDriverManager().install()), options=options)
    
    # Ghim tàng hình vĩnh viễn bằng CDP
    driver.execute_cdp_cmd("Page.addScriptToEvaluateOnNewDocument", {
        "source": "Object.defineProperty(navigator, 'webdriver', {get: () => undefined})"
    })

    try:
        user_lat, user_lon = None, None
        encoded_keyword = urllib.parse.quote(keyword)

        if location_mode == "Nhập địa chỉ cụ thể":
            progress_status.info(f"📍 Đang định vị địa chỉ: {search_location_str}...")
            encoded_address = urllib.parse.quote(search_location_str)
            driver.get(f"https://www.google.com/maps/search/{encoded_address}?hl=vi")
            time.sleep(6)
            
            user_lat, user_lon = extract_coords_from_url(driver.current_url)
            
            if user_lat is None or user_lon is None:
                progress_status.error("❌ Không thể lấy tọa độ từ địa chỉ này. Google Maps chưa load kịp hoặc địa chỉ sai.")
                st.session_state['scraping'] = False
            else:
                progress_status.info(f"✅ Đã chốt tọa độ gốc ({user_lat}, {user_lon}). Bắt đầu tìm '{keyword}' quanh khu vực này...")
                url = f"https://www.google.com/maps/search/{encoded_keyword}/@{user_lat},{user_lon},16z?hl=vi"
        else:
            try:
                user_lat, user_lon = map(float, search_location_str.split(","))
                url = f"https://www.google.com/maps/search/{encoded_keyword}/@{search_location_str},16z?hl=vi"
            except:
                st.error("Tọa độ lỗi! Hãy nhập đúng định dạng: Vĩ độ, Kinh độ")
                st.session_state['scraping'] = False

        if st.session_state['scraping']:
            driver.get(url)
            time.sleep(5) 

            progress_status.info("🔎 Giai đoạn 1/2: Đang tải danh sách bản đồ. Vui lòng đợi bot cuộn trang...")
            links_to_scrape = []
            processed_links = set()
            scroll_attempts = 0
            total_places_found = 0

            while st.session_state['scraping'] and len(links_to_scrape) < max_results:
                places = driver.find_elements(By.CSS_SELECTOR, "a.hfpxzc")
                new_links_found = False

                for place in places:
                    link = place.get_attribute("href")
                    if not link or link in processed_links: continue
                    
                    processed_links.add(link)
                    total_places_found += 1
                    new_links_found = True
                    
                    dist_km = 0.0
                    if user_lat is not None and user_lon is not None:
                        match = re.search(r'!3d(-?\d+\.\d+)!4d(-?\d+\.\d+)', link)
                        if not match: match = re.search(r'@(-?\d+\.\d+),(-?\d+\.\d+)', link)
                        if match:
                            p_lat, p_lon = float(match.group(1)), float(match.group(2))
                            dist_km = calculate_distance(user_lat, user_lon, p_lat, p_lon)
                            if dist_km > radius: continue 
                    
                    links_to_scrape.append({"url": link, "dist": dist_km})
                    if len(links_to_scrape) >= max_results: break
                
                debug_status.write(f"*(Log ngầm: Quét thấy {total_places_found} kết quả -> Lọc ra {len(links_to_scrape)} kết quả trong bán kính {radius}km)*")

                try:
                    feed = driver.find_element(By.XPATH, "//div[@role='feed']")
                    driver.execute_script("arguments[0].scrollTop = arguments[0].scrollHeight", feed)
                    time.sleep(3) 
                except:
                    if places: driver.execute_script("arguments[0].scrollIntoView();", places[-1])
                    time.sleep(3)

                if not new_links_found: 
                    scroll_attempts += 1
                    if scroll_attempts >= 3: break 
                else:
                    scroll_attempts = 0
            
            if len(links_to_scrape) == 0:
                progress_status.warning(f"⚠️ Không tìm thấy kết quả nào thoả mãn. Gợi ý: Hãy nới lỏng bộ lọc hoặc tăng bán kính!")
            else:
                progress_status.info(f"✅ Giai đoạn 1 hoàn tất. Đã bám được {len(links_to_scrape)} kết quả. Bắt đầu chui vào lấy thông tin chi tiết...")

            # --- BƯỚC 3: BÓC TÁCH CHI TIẾT TỪNG QUÁN ---
            count = 0
            price_map = {"Tất cả": "Tất cả", "Giá rẻ (₫)": "₫", "Vừa phải (₫₫)": "₫₫", "Cao cấp (₫₫₫)": "₫₫₫", "Sang trọng (₫₫₫₫)": "₫₫₫₫"}
            target_price = price_map[price_filter]

            for item in links_to_scrape:
                if not st.session_state['scraping']: break
                
                driver.get(item['url'])
                try: WebDriverWait(driver, 5).until(EC.presence_of_element_located((By.CSS_SELECTOR, "h1.DUwDvf")))
                except: pass 
                
                try: name = driver.find_element(By.CSS_SELECTOR, "h1.DUwDvf").text
                except: name = "Không xác định"

                try:
                    status_element = driver.find_element(By.XPATH, "//span[contains(text(), 'Mở cửa') or contains(text(), 'Đóng cửa') or contains(text(), 'Tạm thời đóng cửa')]")
                    status = status_element.text
                except:
                    status = "Không xác định"

                try:
                    info_area = driver.find_element(By.XPATH, "//h1[contains(@class, 'DUwDvf')]/../..").text
                    price_match = re.search(r'(₫+)', info_area)
                    price_level = price_match.group(1) if price_match else "Chưa rõ"
                except:
                    price_level = "Chưa rõ"

                try: phone = driver.find_element(By.CSS_SELECTOR, "button[data-item-id^='phone:tel:']").get_attribute("data-item-id").replace("phone:tel:", "")
                except: phone = ""

                try: website = driver.find_element(By.CSS_SELECTOR, "a[data-item-id='authority']").get_attribute("href")
                except: website = ""

                try:
                    rating_text = driver.find_element(By.CSS_SELECTOR, "div.F7nice").text
                    parts = rating_text.split('\n')
                    rating = float(parts[0].replace(',', '.'))
                    reviews = int(parts[1].replace('(', '').replace(')', '').replace('.', '').replace(',', ''))
                except:
                    rating = 0.0
                    reviews = 0

                if f_phone and not phone: continue
                if f_web and not website: continue
                if rating < min_rating: continue
                if reviews < min_reviews: continue
                if target_price != "Tất cả" and price_level != target_price: continue

                st.session_state['results'].append({
                    "Tên Cửa Hàng": name,
                    "Trạng Thái": status,
                    "Mức Giá": price_level,
                    "Số điện thoại": f"'{phone}" if phone else "", 
                    "Website": website,
                    "Đánh giá": f"{rating} ⭐",
                    "Lượt Reviews": reviews,
                    "Khoảng cách (km)": round(item['dist'], 2) if (user_lat is not None) else "N/A",
                    "Link Bản Đồ": item['url']
                })
                
                count += 1
                progress_status.success(f"🔥 Đang chạy Giai đoạn 2: Bóc tách xong {count}/{len(links_to_scrape)} kết quả...")
                
                df_realtime = pd.DataFrame(st.session_state['results'])
                table_placeholder.dataframe(
                    df_realtime, 
                    use_container_width=True, 
                    hide_index=True, 
                    column_config={"Link Bản Đồ": st.column_config.LinkColumn("Xem Bản Đồ")}
                )
                
            if st.session_state['results']:
                progress_status.success("🎉 Đã hoàn tất toàn bộ tiến trình khai thác!")

    except Exception as e:
        progress_status.error(f"❌ Lỗi mạng hoặc Selenium: {str(e)}")
    finally:
        try: driver.quit()
        except: pass
        st.session_state['scraping'] = False
        
        progress_status.empty() 
        debug_status.empty()
        table_placeholder.empty()

# ==========================================
# KHU VỰC HIỂN THỊ CỐ ĐỊNH (BẢNG CHÍNH THỨC)
# ==========================================
st.write("---")
st.markdown("### 📊 Danh sách Cửa hàng khai thác được")

if st.session_state['results'] and not st.session_state['scraping']:
    df = pd.DataFrame(st.session_state['results'])
    st.dataframe(df, use_container_width=True, hide_index=True, column_config={"Link Bản Đồ": st.column_config.LinkColumn("Xem Bản Đồ")})
    
    csv = df.to_csv(index=False).encode('utf-8-sig')
    st.download_button(label="📥 XUẤT TOÀN BỘ DỮ LIỆU RA CSV", data=csv, file_name='KhaiThac_GMap_Data.csv', mime='text/csv', type="primary", key="download_persistent")
elif not st.session_state['results'] and not st.session_state['scraping']:
    st.info("Hiện chưa có dữ liệu hiển thị. Nhớ nới lỏng bộ lọc (bỏ cái CÓ Website đi) hoặc tăng bán kính lên.")