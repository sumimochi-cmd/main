import streamlit as st
import pandas as pd
import datetime
import os

# --- 設定 ---
USER_FILE = 'm003_users.csv'
PRODUCT_FILE = 'm013_products.csv'
INVENTORY_FILE = 't0052_inventory.csv'

# --- データ読み込み ---
@st.cache_data(ttl=10)
def load_data():
    """CSVファイルを読み込み、なければ空のDataFrameを作成する"""
    if os.path.exists(USER_FILE):
        users_df = pd.read_csv(USER_FILE, dtype={'入力担当者CD': str})
    else:
        users_df = pd.DataFrame({'入力担当者CD': ['000122'], '担当者名称': ['中塚りか']})

    if os.path.exists(PRODUCT_FILE):
        products_df = pd.read_csv(PRODUCT_FILE, dtype={'商品CD': str})
    else:
        products_df = pd.DataFrame({'商品CD': ['h 1A S180'], '商品名称': ['1A S180']})

    if os.path.exists(INVENTORY_FILE):
        inventory_df = pd.read_csv(INVENTORY_FILE, dtype={'伝票番号': int, '商品CD': str, '倉庫CD': str, '棚番': str})
    else:
        inventory_df = pd.DataFrame(columns=[
            '伝票番号', '部署CD', '倉庫CD', '棚番', '商品CD', '棚卸数量', '備考', '登録日', '担当者CD'
        ])
    return users_df, products_df, inventory_df

def save_inventory_data(df):
    """棚卸データをCSVに保存する"""
    df.to_csv(INVENTORY_FILE, index=False)

# --- アプリケーション ---
st.set_page_config(layout="wide")
st.title('モバイル在庫入力システム')

users, products, inventory = load_data()

# --- ログイン処理 ---
if 'logged_in' not in st.session_state:
    st.session_state.logged_in = False

if not st.session_state.logged_in:
    login_user_id = st.text_input('担当者CDを入力してください', key='login_user_id_input')
    if st.button('ログイン'):
        user_record = users[users['入力担当者CD'] == login_user_id]
        if not user_record.empty:
            st.session_state.logged_in = True
            st.session_state.user_id = login_user_id
            st.session_state.user_name = user_record.iloc[0]['担当者名称']
            st.rerun()
        else:
            st.error('担当者CDが見つかりません。')
else:
    st.success(f'ようこそ、{st.session_state.user_name}さん')
    if st.button('ログアウト'):
        del st.session_state.logged_in
        del st.session_state.user_id
        del st.session_state.user_name
        st.rerun()

    # --- メイン機能 ---
    tab1, tab2 = st.tabs(["在庫入力", "検索・修正・削除"])

    # --- 在庫入力タブ ---
    with tab1:
        st.header('在庫データ入力')

        with st.form(key='inventory_form', clear_on_submit=True):
            # 新しい伝票番号を自動採番
            if not inventory.empty:
                next_slip_number = inventory['伝票番号'].max() + 1
            else:
                next_slip_number = 1
            st.markdown(f"### 新規伝票番号: `{next_slip_number}`")

            col1, col2 = st.columns(2)
            with col1:
                warehouse_cd = st.text_input('倉庫CD', '05')
            with col2:
                shelf_no = st.text_input('棚番', '213')

            product_cd = st.text_input('商品CD')

            # 商品CDが入力されたら商品名を表示
            if product_cd:
                product_name = products[products['商品CD'] == product_cd]
                if not product_name.empty:
                    st.info(f"商品名: {product_name.iloc[0]['商品名称']}")
                else:
                    st.warning('商品マスタに存在しない商品CDです。')

            quantity = st.number_input('棚卸数量', min_value=0, step=1)
            remarks = st.text_area('備考')

            submit_button = st.form_submit_button(label='登録')

            if submit_button:
                if not product_cd or quantity == 0:
                    st.error('商品CDと棚卸数量を入力してください。')
                else:
                    new_data = {
                        '伝票番号': next_slip_number,
                        '部署CD': '31', # 固定値
                        '倉庫CD': warehouse_cd,
                        '棚番': shelf_no,
                        '商品CD': product_cd,
                        '棚卸数量': quantity,
                        '備考': remarks,
                        '登録日': datetime.datetime.now().strftime('%Y/%m/%d %H:%M:%S'),
                        '担当者CD': st.session_state.user_id
                    }
                    # DataFrameに追加
                    new_df = pd.DataFrame([new_data])
                    inventory = pd.concat([inventory, new_df], ignore_index=True)
                    save_inventory_data(inventory)
                    st.success(f'伝票番号 {next_slip_number} で在庫を登録しました。')
                    st.cache_data.clear() # キャッシュをクリアして再読み込み

    # --- 検索・修正・削除タブ ---
    with tab2:
        st.header('検索・修正・削除')

        search_col1, search_col2 = st.columns([1,1])
        with search_col1:
            search_slip_no = st.text_input('伝票番号で検索')
        with search_col2:
            search_product_cd = st.text_input('商品CDで検索')

        # 検索ロジック
        search_results = inventory.copy()
        if search_slip_no:
            try:
                search_results = search_results[search_results['伝票番号'] == int(search_slip_no)]
            except ValueError:
                st.error("伝票番号は数字で入力してください。")
                search_results = pd.DataFrame() # エラー時は結果を空にする

        if search_product_cd:
            search_results = search_results[search_results['商品CD'].str.contains(search_product_cd, na=False)]

        st.write(f'{len(search_results)}件見つかりました。')

        # 検索結果を編集可能フォームで表示
        if not search_results.empty:
            for index, row in search_results.iterrows():
                st.markdown("---")
                unique_key = f"rec_{index}"
                st.markdown(f"**伝票番号: {row['伝票番号']}**")

                col1, col2 = st.columns(2)
                with col1:
                    new_qty = st.number_input('棚卸数量', value=row['棚卸数量'], key=f'qty_{unique_key}')
                with col2:
                    new_remarks = st.text_area('備考', value=row['備考'], key=f'rem_{unique_key}')

                update_button = st.button('修正', key=f'upd_{unique_key}')
                delete_button = st.button('削除', key=f'del_{unique_key}', type="primary")

                if update_button:
                    inventory.loc[index, '棚卸数量'] = new_qty
                    inventory.loc[index, '備考'] = new_remarks
                    save_inventory_data(inventory)
                    st.success(f"伝票番号 {row['伝票番号']} を更新しました。")
                    st.cache_data.clear()
                    st.rerun()

                if delete_button:
                    inventory = inventory.drop(index)
                    save_inventory_data(inventory)
                    st.success(f"伝票番号 {row['伝票番号']} を削除しました。")
                    st.cache_data.clear()
                    st.rerun()