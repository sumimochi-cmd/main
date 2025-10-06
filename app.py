import streamlit as st
import pandas as pd
import pyodbc
import datetime

# --- データベース接続設定 ---
# ご自身の環境に合わせて、以下の接続情報を編集してください。
# SQL Server 2008に接続するためには、適切なODBCドライバが必要です。
# 例: 'ODBC Driver 17 for SQL Server'
# ドライバはMicrosoftのウェブサイトからダウンロードできます。
DB_CONFIG = {
    'driver': '{SQL Server}', # 使用するODBCドライバ名
    'server': '192.168.1.97',  # サーバーのIPアドレス
    'database': 'N-JASI', # データベース名
    'username': 'sa', # ユーザー名
    'password': ''  # パスワード
}

# --- テーブル名設定 ---
# データベース内のテーブル名を指定してください。
TABLE_USERS = 'm003_users'
TABLE_PRODUCTS = 'm013_products'
TABLE_INVENTORY = 't0052_inventory'


# --- データベース接続 ---
def get_connection():
    """データベースへの接続を確立し、接続オブジェクトを返します。"""
    try:
        # 接続文字列を作成
        conn_str = (
            f"DRIVER={DB_CONFIG['driver']};"
            f"SERVER={DB_CONFIG['server']};"
            f"DATABASE={DB_CONFIG['database']};"
            f"UID={DB_CONFIG['username']};"
            f"PWD={DB_CONFIG['password']};"
            f"TIMEOUT=30;"  # 接続タイムアウトを30秒に設定
        )
        # データベースに接続
        return pyodbc.connect(conn_str)
    except pyodbc.Error as ex:
        # 接続エラーが発生した場合、詳細なエラーメッセージと解決策のヒントを表示してアプリを停止
        st.error("データベース接続に失敗しました。")
        st.error(f"エラー詳細: {ex}")
        st.info(
            """
            **接続問題を解決するためのヒント:**

            1.  **ODBCドライバの確認:**
                - `app.py`の`DB_CONFIG['driver']`で指定されているドライバ (`{SQL Server}`) が、お使いの環境にインストールされているか確認してください。
                - 不明な場合は、`ODBC Driver 17 for SQL Server` や `ODBC Driver 18 for SQL Server` など、より具体的なドライバ名に変更してみてください。

            2.  **サーバー接続の確認:**
                - サーバーのIPアドレス (`192.168.1.97`) が正しいか確認してください。
                - このアプリケーションが動作しているマシンから、データベースサーバーへネットワーク的に到達可能か（例: `ping`コマンド）確認してください。
                - ファイアウォールがSQL Serverのポート（デフォルト: 1433）への接続をブロックしていないか確認してください。

            3.  **認証情報の確認:**
                - データベース名、ユーザー名、パスワードが正しいか確認してください。
            """
        )
        st.stop()
    except Exception as e:
        st.error(f"予期せぬエラーが発生しました: {e}")
        st.stop()


# --- データ操作関数 ---

@st.cache_data(ttl=10) # 10秒間キャッシュを保持
def load_data():
    """
    データベースから必要なテーブル（ユーザー、商品、在庫）を読み込み、
    PandasのDataFrameとして返します。
    """
    try:
        conn = get_connection() # データベース接続を取得

        # SQLクエリを定義
        # dtypeを指定することで、読み込み時のデータ型を保証します。
        users_df = pd.read_sql(f"SELECT * FROM {TABLE_USERS}", conn, dtype={'入力担当者CD': str})
        products_df = pd.read_sql(f"SELECT * FROM {TABLE_PRODUCTS}", conn, dtype={'商品CD': str})
        inventory_df = pd.read_sql(f"SELECT * FROM {TABLE_INVENTORY}", conn, dtype={'伝票番号': int, '商品CD': str, '倉庫CD': str, '棚番': str})

        return users_df, products_df, inventory_df

    except pd.io.sql.DatabaseError as e:
        # テーブルが存在しない場合などのエラーを捕捉
        st.error(f"データの読み込みに失敗しました: {e}")
        st.info("指定されたテーブル名がデータベースに存在するか確認してください。")
        # エラーが発生した場合、空のDataFrameを返す
        return pd.DataFrame(), pd.DataFrame(), pd.DataFrame()
    finally:
        # 接続を閉じる
        if 'conn' in locals() and conn:
            conn.close()


def execute_query(query, params=None):
    """
    SQLクエリ（INSERT, UPDATE, DELETE）を実行します。
    SQLインジェクションを防ぐため、パラメータ化クエリを使用します。
    """
    try:
        conn = get_connection() # データベース接続を取得
        cursor = conn.cursor()
        if params:
            cursor.execute(query, params)
        else:
            cursor.execute(query)
        conn.commit() # 変更を確定
        return True
    except pyodbc.Error as e:
        st.error(f"データベース操作に失敗しました: {e}")
        return False
    finally:
        if 'conn' in locals() and conn:
            conn.close()


# --- Streamlit アプリケーション ---

# ページ全体のレイアウトをワイドに設定
st.set_page_config(layout="wide")
# アプリケーションのタイトルを設定
st.title('モバイル在庫入力システム (SQL Server版)')

# データベースからデータを読み込む
users, products, inventory = load_data()

# --- ログイン機能 ---
# セッション状態でログイン状態を管理
if 'logged_in' not in st.session_state:
    st.session_state.logged_in = False

# ログインしていない場合の処理
if not st.session_state.logged_in:
    st.header("ログイン")
    login_user_id = st.text_input('担当者CDを入力してください', key='login_user_id_input')

    if st.button('ログイン'):
        # 入力された担当者CDがユーザーテーブルに存在するか確認
        user_record = users[users['入力担当者CD'] == login_user_id]
        if not user_record.empty:
            # ログイン成功
            st.session_state.logged_in = True
            st.session_state.user_id = login_user_id
            st.session_state.user_name = user_record.iloc[0]['担当者名称']
            st.rerun() # 画面を再読み込みしてメイン画面へ
        else:
            # ログイン失敗
            st.error('担当者CDが見つかりません。')
else:
    # ログイン済みの場合の処理
    st.success(f'ようこそ、{st.session_state.user_name}さん')
    if st.button('ログアウト'):
        # セッション情報を削除してログアウト
        del st.session_state.logged_in
        del st.session_state.user_id
        del st.session_state.user_name
        st.rerun() # 画面を再読み込みしてログイン画面へ

    # --- メイン機能（タブ表示） ---
    tab1, tab2 = st.tabs(["在庫入力", "検索・修正・削除"])

    # --- 在庫入力タブ ---
    with tab1:
        st.header('在庫データ入力')

        # 入力フォームを作成
        with st.form(key='inventory_form', clear_on_submit=True):
            # 新しい伝票番号をDBから取得して表示
            if not inventory.empty:
                next_slip_number = inventory['伝票番号'].max() + 1
            else:
                next_slip_number = 1
            st.markdown(f"### 新規伝票番号: `{next_slip_number}`")

            # 入力フィールドを2列で表示
            col1, col2 = st.columns(2)
            with col1:
                warehouse_cd = st.text_input('倉庫CD', '05')
            with col2:
                shelf_no = st.text_input('棚番', '213')

            product_cd = st.text_input('商品CD')

            # 商品CDが入力されたら、商品マスタを検索して商品名を表示
            if product_cd:
                product_name_record = products[products['商品CD'] == product_cd]
                if not product_name_record.empty:
                    st.info(f"商品名: {product_name_record.iloc[0]['商品名称']}")
                else:
                    st.warning('商品マータに存在しない商品CDです。')

            quantity = st.number_input('棚卸数量', min_value=0, step=1)
            remarks = st.text_area('備考')

            # 登録ボタン
            submit_button = st.form_submit_button(label='登録')

            if submit_button:
                # 入力チェック
                if not product_cd or quantity == 0:
                    st.error('商品CDと棚卸数量を入力してください。')
                else:
                    # データベースに登録するSQLクエリ
                    query = f"""
                        INSERT INTO {TABLE_INVENTORY}
                        (伝票番号, 部署CD, 倉庫CD, 棚番, 商品CD, 棚卸数量, 備考, 登録日, 担当者CD)
                        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """
                    # クエリに渡すパラメータ
                    params = (
                        next_slip_number,
                        '31', # 部署CDは固定値
                        warehouse_cd,
                        shelf_no,
                        product_cd,
                        quantity,
                        remarks,
                        datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
                        st.session_state.user_id
                    )

                    # クエリを実行
                    if execute_query(query, params):
                        st.success(f'伝票番号 {next_slip_number} で在庫を登録しました。')
                        st.cache_data.clear() # データを再読み込みするためにキャッシュをクリア
                        # st.rerun() # 連続入力のために再実行はしない

    # --- 検索・修正・削除タブ ---
    with tab2:
        st.header('検索・修正・削除')

        # 検索条件の入力フィールド
        search_col1, search_col2 = st.columns([1,1])
        with search_col1:
            search_slip_no = st.text_input('伝票番号で検索')
        with search_col2:
            search_product_cd = st.text_input('商品CDで検索')

        # 検索ロジック（DataFrameに対してフィルタリング）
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

        # 検索結果を一件ずつ表示し、修正・削除フォームを提供
        if not search_results.empty:
            for index, row in search_results.iterrows():
                st.markdown("---")
                unique_key = f"rec_{row['伝票番号']}_{index}" # よりユニークなキー
                st.markdown(f"**伝票番号: {row['伝票番号']}**")

                col1, col2 = st.columns(2)
                with col1:
                    new_qty = st.number_input('棚卸数量', value=row['棚卸数量'], key=f'qty_{unique_key}')
                with col2:
                    new_remarks = st.text_area('備考', value=row['備考'], key=f'rem_{unique_key}')

                update_button = st.button('修正', key=f'upd_{unique_key}')
                delete_button = st.button('削除', key=f'del_{unique_key}', type="primary")

                # 修正ボタンが押された時の処理
                if update_button:
                    query = f"""
                        UPDATE {TABLE_INVENTORY}
                        SET 棚卸数量 = ?, 備考 = ?
                        WHERE 伝票番号 = ? AND 商品CD = ?
                    """
                    # 複合主キーなどを想定し、複数の条件でレコードを特定
                    # ここでは伝票番号と商品CDで特定する例
                    params = (new_qty, new_remarks, row['伝票番号'], row['商品CD'])

                    if execute_query(query, params):
                        st.success(f"伝票番号 {row['伝票番号']} を更新しました。")
                        st.cache_data.clear() # キャッシュをクリア
                        st.rerun() # 画面を再読み込み

                # 削除ボタンが押された時の処理
                if delete_button:
                    query = f"DELETE FROM {TABLE_INVENTORY} WHERE 伝票番号 = ? AND 商品CD = ?"
                    params = (row['伝票番号'], row['商品CD'])

                    if execute_query(query, params):
                        st.success(f"伝票番号 {row['伝票番号']} を削除しました。")
                        st.cache_data.clear() # キャッシュをクリア
                        st.rerun() # 画面を再読み込み