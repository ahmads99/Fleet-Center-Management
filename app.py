import os, io, json, sqlite3, hashlib, hmac, secrets, uuid, re
from pathlib import Path
from datetime import datetime, date, timedelta
from zoneinfo import ZoneInfo
import pandas as pd
import streamlit as st
import qrcode
from urllib.parse import quote

st.set_page_config(page_title='Fleet Command Center', page_icon='🚚', layout='wide')

# Modern Streamlit-native UI theme. No external JS or Flowbite runtime required.
def apply_theme():
    st.markdown("""
    <style>
    @import url('https://fonts.googleapis.com/css2?family=DM+Sans:wght@400;500;600;700;800&display=swap');
    :root { --brand:#d40511; --accent:#ffcc00; --ink:#172234; --muted:#66758a; --line:#e7ebf1; --surface:#ffffff; --canvas:#f5f7fb; }
    html, body, [class*="css"], [data-testid="stApp"] {font-family:'DM Sans',system-ui,sans-serif;}
    [data-testid="stAppViewContainer"] {background:var(--canvas);}
    [data-testid="stHeader"] {background:transparent;}
    .block-container {max-width:1450px;padding-top:1.6rem;padding-bottom:3rem;}
    [data-testid="stSidebar"] {background:#172234; border-right:0;}
    [data-testid="stSidebar"] * {color:#f4f6fa;}
    [data-testid="stSidebar"] [data-testid="stRadio"] label {border-radius:10px;}
    h1 {font-weight:800!important;letter-spacing:-.035em!important;color:var(--ink)!important;font-size:2rem!important;}
    h2,h3 {font-weight:750!important;color:var(--ink)!important;letter-spacing:-.02em;}
    [data-testid="stCaptionContainer"],.stCaption {color:var(--muted)!important;}
    [data-testid="stVerticalBlockBorderWrapper"] > div {border-radius:16px;}
    [data-testid="stMetric"] {background:#fff;padding:18px 20px;border:1px solid var(--line);border-radius:16px;box-shadow:0 4px 18px rgba(20,30,50,.035);min-height:112px;}
    [data-testid="stMetricLabel"] {font-weight:650;color:var(--muted);}
    [data-testid="stMetricValue"] {color:var(--ink);font-weight:800;letter-spacing:-.04em;}
    [data-testid="stForm"], [data-testid="stExpander"] {background:#fff;border:1px solid var(--line);border-radius:16px;box-shadow:0 5px 24px rgba(25,39,64,.035);}
    [data-testid="stForm"] {padding:1.2rem;}
    div.stButton > button[kind="primary"],div.stFormSubmitButton > button[kind="primary"] {background:var(--brand);border:1px solid var(--brand);color:white;border-radius:10px;font-weight:750;min-height:43px;box-shadow:0 3px 8px rgba(212,5,17,.13);}
    div.stButton > button[kind="primary"]:hover,div.stFormSubmitButton > button[kind="primary"]:hover {background:#aa0410;border-color:#aa0410;}
    div.stDownloadButton button {border-radius:10px;font-weight:700;border:1px solid #d6dce5;background:white;}
    div[data-baseweb="input"] > div,div[data-baseweb="select"] > div,textarea {border-radius:10px!important;border-color:#dce2ea!important;}
    [data-testid="stDataFrame"] {border-radius:14px;overflow:hidden;border:1px solid var(--line);}
    .fleet-hero {background:linear-gradient(115deg,#202e43 0%,#162134 66%,#354258 100%);color:white;padding:27px 30px;border-radius:20px;margin:0 0 22px;position:relative;overflow:hidden;}
    .fleet-hero:after {content:'';position:absolute;right:-40px;top:-75px;width:260px;height:260px;border:35px solid rgba(255,204,0,.12);border-radius:50%;pointer-events:none;}
    .fleet-hero .eyebrow {color:#ffcc00;font-weight:800;font-size:.72rem;letter-spacing:.16em;text-transform:uppercase;}
    .fleet-hero .title {font-size:1.75rem;font-weight:800;letter-spacing:-.03em;margin:8px 0 6px;}
    .fleet-hero .desc {color:#cbd4e2;font-size:.92rem;max-width:620px;}
    .fleet-section {font-size:1.1rem;font-weight:800;color:#1c293b;margin:20px 0 10px;}
    .fleet-pill {display:inline-block;background:#fff7d9;color:#6e4d00;padding:5px 11px;border-radius:30px;font-size:.76rem;font-weight:750;}
    @media(max-width:640px) {.block-container {padding:1rem .75rem 3rem;} .fleet-hero {padding:20px;border-radius:15px;} .fleet-hero .title {font-size:1.4rem;} [data-testid="stMetric"] {padding:12px;min-height:96px;} h1 {font-size:1.55rem!important;} }
    </style>
    """, unsafe_allow_html=True)


def hero(eyebrow, title, desc):
    from html import escape
    st.markdown(f'<div class="fleet-hero"><div class="eyebrow">{escape(eyebrow)}</div><div class="title">{escape(title)}</div><div class="desc">{escape(desc)}</div></div>',unsafe_allow_html=True)

TZ=ZoneInfo('Asia/Jakarta')
ROOT=Path(os.getenv('FLEET_DATA_DIR','fleet_data')); ROOT.mkdir(parents=True,exist_ok=True)
DB=ROOT/'fleet.db'; PHOTO=ROOT/'photos'; PHOTO.mkdir(exist_ok=True)
PHOTOS=['Depan','Belakang','Kiri','Kanan','Dashboard / Odometer']
ITEMS=['Kaca depan / cermin','Pembersih & pencuci kaca depan','Plat nomor & baut','Lampu indikator & lampu stop','Klakson & peringatan','Sabuk pengaman 3 titik','Sistem rem','Jaring pengaman tidur (jika tersedia)','GPS terpasang dan berfungsi','Indikator dashboard / speedometer','Kondisi aki','Level oli','Kebocoran di bawah kendaraan','Air radiator','Ban: tapak >3 mm dan kondisi baik','Seal & gembok','Reflektor & marka','Body / wing / pompa angin','Kartu bensin (jika aplikatif)','Sling pengikat muatan','APAR tersedia dan tidak expired','Senter','Segitiga pengaman','Ganjal roda 2 buah','Kotak P3K','Terpal','Jas hujan','Trolley']
DECL=['Saya sehat dan fit mengoperasikan kendaraan','Saya sudah beristirahat cukup (minimal 8 jam tidur)','SIM saya masih berlaku dan sesuai jenis kendaraan','Saya tidak dalam pengaruh alkohol, obat, atau kondisi yang mengganggu mengemudi','Saya mampu menjalankan pekerjaan dengan aman','Semua kerusakan telah saya laporkan','Saya sudah memeriksa seluruh komponen dengan benar']

def now(): return datetime.now(TZ).isoformat(timespec='seconds')
def conn():
    c=sqlite3.connect(DB,timeout=30); c.row_factory=sqlite3.Row; c.execute('PRAGMA journal_mode=WAL'); c.execute('PRAGMA foreign_keys=ON'); return c

def init():
    with conn() as c:
        c.executescript('''CREATE TABLE IF NOT EXISTS users(username TEXT PRIMARY KEY,password_hash TEXT NOT NULL,role TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS fleet(plate TEXT PRIMARY KEY,truck_type TEXT,model TEXT,year INTEGER,vendor TEXT,pool TEXT,driver TEXT,phone TEXT,stnk TEXT,kir TEXT,service_interval INTEGER DEFAULT 10000,last_service_km INTEGER DEFAULT 0,last_km INTEGER DEFAULT 0);
        CREATE TABLE IF NOT EXISTS inspections(id TEXT NOT NULL,plate TEXT NOT NULL REFERENCES fleet(plate),stage TEXT NOT NULL CHECK(stage IN ('pra','pasca')),created_at TEXT NOT NULL,driver TEXT NOT NULL,trip_destination TEXT,trailer TEXT,nik TEXT,fuel TEXT,checks TEXT NOT NULL,notes TEXT NOT NULL,declarations INTEGER NOT NULL,signature_name TEXT NOT NULL,photos TEXT NOT NULL,result TEXT NOT NULL,verification TEXT NOT NULL DEFAULT 'Menunggu',verifier TEXT,verified_at TEXT,verify_note TEXT, PRIMARY KEY(id,stage));
        CREATE TABLE IF NOT EXISTS km_logs(id TEXT PRIMARY KEY,plate TEXT NOT NULL REFERENCES fleet(plate),created_at TEXT NOT NULL,driver TEXT,start_km INTEGER NOT NULL,end_km INTEGER NOT NULL,distance INTEGER NOT NULL,destination TEXT,fuel_liters REAL,photo TEXT);
        CREATE INDEX IF NOT EXISTS idx_inspection_plate_time ON inspections(plate,created_at);
        CREATE INDEX IF NOT EXISTS idx_km_plate_time ON km_logs(plate,created_at);''')
        if not c.execute('SELECT 1 FROM users LIMIT 1').fetchone():
            password=os.getenv('FLEET_ADMIN_PASSWORD')
            if password:
                c.execute('INSERT INTO users VALUES (?,?,?)',('admin',hash_password(password),'admin'))

def hash_password(p):
    salt=secrets.token_bytes(16); key=hashlib.pbkdf2_hmac('sha256',p.encode(),salt,250000)
    return salt.hex()+':'+key.hex()
def check_password(p,stored):
    try:
        s,k=stored.split(':'); return hmac.compare_digest(hashlib.pbkdf2_hmac('sha256',p.encode(),bytes.fromhex(s),250000),bytes.fromhex(k))
    except Exception: return False

def read(sql,args=()):
    with conn() as c: return pd.read_sql_query(sql,c,params=args)
def unit(plate):
    with conn() as c: return c.execute('SELECT * FROM fleet WHERE plate=?',(plate,)).fetchone()
def save_photo(file,tag):
    data=file.getvalue()
    if len(data)>8*1024*1024: raise ValueError('Foto maksimal 8 MB per file.')
    if not (data.startswith(b'\xff\xd8\xff') or data.startswith(b'\x89PNG\r\n\x1a\n') or data.startswith(b'RIFF') and data[8:12]==b'WEBP'):
        raise ValueError('Format foto harus JPG, PNG atau WEBP.')
    ext='.jpg' if data.startswith(b'\xff') else '.png' if data.startswith(b'\x89PNG') else '.webp'
    PHOTO.mkdir(parents=True, exist_ok=True)
    safe_tag = re.sub(r'[^A-Za-z0-9_-]+', '_', str(tag)).strip('_')[:60] or 'photo'
    name = uuid.uuid4().hex + '_' + safe_tag + ext
    (PHOTO / name).write_bytes(data)
    return name

def status_badge(v):
    return {'Baik':'🟢 Baik','Ada Masalah':'🔴 Ada Masalah','Menunggu':'🟡 Menunggu','Disetujui':'✅ Disetujui','Ditolak':'⛔ Ditolak'}.get(v,v)

def login():
    st.title('🚚 Fleet Command Center')
    st.caption('Login Control Tower. Driver mengakses halaman Driver Portal menggunakan QR/link unit.')
    with st.form('login'):
        username=st.text_input('Username'); password=st.text_input('Password',type='password'); submit=st.form_submit_button('Masuk',type='primary')
    if submit:
        with conn() as c: row=c.execute('SELECT * FROM users WHERE username=?',(username,)).fetchone()
        if row and check_password(password,row['password_hash']): st.session_state.user=username; st.session_state.role=row['role']; st.rerun()
        else: st.error('Username atau password salah.')
    if not os.getenv('FLEET_ADMIN_PASSWORD') and read('SELECT * FROM users').empty:
        st.error('Set FLEET_ADMIN_PASSWORD di environment/secrets server sebelum menjalankan aplikasi.')

def driver_portal(plate):
    u=unit(plate)
    if not u: st.error('Unit tidak ditemukan. Hubungi admin.'); return
    hero('DRIVER SELF-SERVICE','Driver Portal','Pemeriksaan kendaraan dan laporan perjalanan langsung dari HP.')
    st.subheader(u['plate']); st.caption(f"{u['truck_type']} • {u['driver']} • KM terakhir: {u['last_km']:,}")
    mode=st.radio('Pilih laporan',['Inspeksi PPA','Laporan Kilometer'],horizontal=True)
    if mode=='Laporan Kilometer':
        with st.form('km'):
            driver=st.text_input('Nama driver',value=u['driver'] or '')
            st.metric('KM Awal (server)',f"{u['last_km']:,}")
            end=st.number_input('KM Akhir',min_value=0,step=1,value=int(u['last_km']))
            destination=st.text_input('Tujuan'); fuel=st.number_input('BBM diisi (liter)',min_value=0.0,step=1.0)
            photo=st.file_uploader('Foto odometer (wajib)',type=['jpg','jpeg','png','webp'],key='odo')
            submitted=st.form_submit_button('Simpan KM',type='primary')
        if submitted:
            try:
                if not driver.strip() or not photo: raise ValueError('Driver dan foto odometer wajib diisi.')
                with conn() as c:
                    c.execute('BEGIN IMMEDIATE')
                    current=c.execute('SELECT last_km FROM fleet WHERE plate=?',(plate,)).fetchone()['last_km']
                    if end<current: raise ValueError(f'KM akhir tidak boleh kurang dari KM terakhir server ({current}).')
                    path=save_photo(photo,'odometer')
                    c.execute('INSERT INTO km_logs VALUES (?,?,?,?,?,?,?,?,?,?)',(uuid.uuid4().hex,plate,now(),driver,current,int(end),int(end)-current,destination,fuel,path))
                    c.execute('UPDATE fleet SET last_km=? WHERE plate=?',(int(end),plate))
                st.success('Laporan KM berhasil tersimpan.'); st.balloons()
            except Exception as e: st.error(str(e))
        return
    with conn() as c:
        pending=c.execute("SELECT id FROM inspections WHERE plate=? AND stage='pra' AND NOT EXISTS(SELECT 1 FROM inspections p WHERE p.stage='pasca' AND p.id=inspections.id) ORDER BY created_at DESC LIMIT 1",(plate,)).fetchone()
    stage=st.radio('Tahap',['Pra perjalanan','Pasca perjalanan'],index=1 if pending else 0,horizontal=True)
    is_pasca=stage.startswith('Pasca')
    if is_pasca and not pending: st.warning('Belum ada PPA Pra yang menunggu Pasca.'); return
    if not is_pasca and pending: st.warning('Masih ada PPA Pra yang menunggu Pasca. Selesaikan terlebih dahulu.'); return
    with st.form('ppa',clear_on_submit=False):
        st.subheader('1. Informasi perjalanan')
        driver=st.text_input('Pengemudi 1 *',value=u['driver'] or '')
        nik=st.text_input('NIK'); trailer=st.text_input('Plat trailer'); dest=st.text_input('Tujuan')
        fuel=st.selectbox('Level BBM',['','E','1/4','1/2','3/4','F'])
        st.subheader('2. Foto kendaraan (5 wajib)')
        photos={k:st.file_uploader(k,type=['jpg','jpeg','png','webp'],key='ppa_'+k) for k in PHOTOS}
        st.subheader('3. Ceklis komponen')
        checks={}; notes={}
        for i,item in enumerate(ITEMS):
            a,b=st.columns([2,1]); checks[item]=a.selectbox(f'{i+1}. {item}',['Pilih','Baik','Rusak','N/A'],key='c'+str(i))
            if checks[item]=='Rusak': notes[item]=b.text_input('Deskripsi masalah',key='n'+str(i))
        st.subheader('4. Deklarasi driver')
        for d in DECL: st.write('• '+d)
        agree=st.checkbox('Saya menyatakan seluruh deklarasi di atas benar')
        signature=st.text_input('Nama lengkap sebagai tanda tangan elektronik (ketik ulang) *')
        submitted=st.form_submit_button('Kirim PPA',type='primary')
    if submitted:
        try:
            if not driver.strip() or not fuel or not signature.strip() or not agree: raise ValueError('Lengkapi driver, BBM, deklarasi, dan tanda tangan.')
            if any(v=='Pilih' for v in checks.values()): raise ValueError('Seluruh 28 komponen wajib diperiksa.')
            if any(v=='Rusak' and not notes.get(k,'').strip() for k,v in checks.items()): raise ValueError('Item rusak wajib memiliki deskripsi masalah.')
            if any(f is None for f in photos.values()): raise ValueError('Seluruh 5 foto kendaraan wajib diunggah.')
            result='Ada Masalah' if 'Rusak' in checks.values() else 'Baik'
            with conn() as c:
                c.execute('BEGIN IMMEDIATE')
                latest=c.execute("SELECT id FROM inspections WHERE plate=? AND stage='pra' AND NOT EXISTS(SELECT 1 FROM inspections p WHERE p.stage='pasca' AND p.id=inspections.id) ORDER BY created_at DESC LIMIT 1",(plate,)).fetchone()
                if is_pasca and not latest: raise ValueError('PPA Pra belum tersedia.')
                if not is_pasca and latest: raise ValueError('Selesaikan PPA Pasca sebelumnya.')
                paths={k:save_photo(f,k.replace(' ','_')) for k,f in photos.items()}
                c.execute('INSERT INTO inspections(id,plate,stage,created_at,driver,trip_destination,trailer,nik,fuel,checks,notes,declarations,signature_name,photos,result) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)',
                    (latest['id'] if is_pasca else uuid.uuid4().hex,plate,'pasca' if is_pasca else 'pra',now(),driver,dest,trailer,nik,fuel,json.dumps(checks,ensure_ascii=False),json.dumps(notes,ensure_ascii=False),1,signature, json.dumps(paths),result))
            st.success('PPA berhasil tersimpan dan muncul di dashboard Control Tower.')
        except Exception as e: st.error(str(e))

def qr_png(url):
    img=qrcode.make(url); out=io.BytesIO(); img.save(out,format='PNG'); return out.getvalue()

def dashboard():
    hero('OPERATIONS INTELLIGENCE', 'Fleet Command Center',
         'Visibilitas armada, compliance, inspeksi dan kilometer dalam satu dashboard.')
    fleet=read('SELECT * FROM fleet')
    insp=read('SELECT * FROM inspections ORDER BY created_at DESC')
    km=read('SELECT * FROM km_logs ORDER BY created_at DESC')
    st.markdown('<div class="fleet-section">Overview & filters</div>',unsafe_allow_html=True)
    f1,f2,f3,f4=st.columns([1.2,1.2,1.2,1.1])
    pools=sorted(fleet['pool'].dropna().astype(str).unique().tolist()) if not fleet.empty else []
    vendors=sorted(fleet['vendor'].dropna().astype(str).unique().tolist()) if not fleet.empty else []
    types=sorted(fleet['truck_type'].dropna().astype(str).unique().tolist()) if not fleet.empty else []
    pool=f1.selectbox('Pool',['Semua']+pools)
    vendor=f2.selectbox('Vendor',['Semua']+vendors)
    truck=f3.selectbox('Jenis Unit',['Semua']+types)
    period=f4.selectbox('Periode laporan',['7 hari','30 hari','90 hari','Semua'])
    f=fleet.copy()
    for col,value in [('pool',pool),('vendor',vendor),('truck_type',truck)]:
        if value!='Semua' and not f.empty: f=f[f[col].fillna('').astype(str)==value]
    plates=f['plate'].tolist() if not f.empty else []
    if not insp.empty:
        i=insp[insp['plate'].isin(plates)].copy()
        i['dt']=pd.to_datetime(i['created_at'],errors='coerce',utc=True)
    else: i=insp.copy()
    if not km.empty:
        k=km[km['plate'].isin(plates)].copy()
        k['dt']=pd.to_datetime(k['created_at'],errors='coerce',utc=True)
    else: k=km.copy()
    if period!='Semua':
        days=int(period.split()[0]); cutoff=pd.Timestamp.now(tz='UTC')-pd.Timedelta(days=days)
        if not i.empty: i=i[i['dt']>=cutoff]
        if not k.empty: k=k[k['dt']>=cutoff]
    if not f.empty:
        f=f.copy()
        for c in ['last_service_km','service_interval','last_km']:
            f[c]=pd.to_numeric(f[c],errors='coerce').fillna(0)
        f['Sisa Service KM']=f['last_service_km']+f['service_interval']-f['last_km']
        today=pd.Timestamp.now(tz='Asia/Jakarta').date()
        def doc_days(v):
            dt=pd.to_datetime(v,errors='coerce')
            return (dt.date()-today).days if pd.notna(dt) else None
        f['Sisa STNK Hari']=f['stnk'].map(doc_days)
        f['Sisa KIR Hari']=f['kir'].map(doc_days)
        f['Service Status']=f['Sisa Service KM'].apply(lambda x:'Overdue' if x<0 else 'Due Soon' if x<=500 else 'Normal')
        f['Document Status']=f.apply(lambda r:'Expired' if any(v is not None and v<0 for v in [r['Sisa STNK Hari'],r['Sisa KIR Hari']]) else 'Due Soon' if any(v is not None and v<=30 for v in [r['Sisa STNK Hari'],r['Sisa KIR Hari']]) else 'Unknown' if any(v is None for v in [r['Sisa STNK Hari'],r['Sisa KIR Hari']]) else 'Valid',axis=1)
    st.markdown('<div class="fleet-section">Key performance indicators</div>',unsafe_allow_html=True)
    m=st.columns(4)
    m[0].metric('Total Armada',len(f))
    m[1].metric('Inspeksi Bermasalah',int((i['result']=='Ada Masalah').sum()) if not i.empty else 0)
    m[2].metric('Menunggu Verifikasi',int((i['verification']=='Menunggu').sum()) if not i.empty else 0)
    m[3].metric('Service Due / Overdue',int((f['Sisa Service KM']<=500).sum()) if not f.empty else 0)
    m=st.columns(4)
    m[0].metric('STNK/KIR Expired',int((f['Document Status']=='Expired').sum()) if not f.empty else 0)
    m[1].metric('Dokumen Due ≤30 Hari',int((f['Document Status']=='Due Soon').sum()) if not f.empty else 0)
    m[2].metric('Total KM Dilaporkan',f"{int(pd.to_numeric(k['distance'],errors='coerce').fillna(0).sum()):,}" if not k.empty else '0')
    m[3].metric('PPA Submitted',len(i))
    st.markdown('<div class="fleet-section">Operational insights</div>',unsafe_allow_html=True)
    c1,c2=st.columns(2)
    with c1:
        st.markdown('**Status inspeksi**')
        if i.empty: st.info('Belum ada inspeksi pada filter ini.')
        else:
            counts=i['result'].fillna('Tidak diketahui').value_counts().rename_axis('Status').reset_index(name='Jumlah')
            st.bar_chart(counts.set_index('Status'),height=240)
    with c2:
        st.markdown('**Distribusi armada per vendor**')
        if f.empty: st.info('Belum ada unit pada filter ini.')
        else:
            v=f['vendor'].fillna('Tidak diketahui').replace('','Tidak diketahui').value_counts().head(12)
            st.bar_chart(v,height=240)
    if not i.empty:
        st.markdown('**Tren inspeksi harian**')
        trend=i.copy(); trend['Tanggal']=trend['dt'].dt.tz_convert('Asia/Jakarta').dt.date
        trend=trend.groupby(['Tanggal','result']).size().unstack(fill_value=0)
        st.line_chart(trend,height=225)
    tab1,tab2,tab3,tab4=st.tabs(['🚛 Fleet & Compliance','📋 Detail PPA','🛣️ Detail Kilometer','⚠️ Action Required'])
    with tab1:
        if f.empty: st.info('Tidak ada data armada.')
        else:
            columns=['plate','truck_type','model','vendor','pool','driver','phone','stnk','kir','last_km','Sisa Service KM','Service Status','Sisa STNK Hari','Sisa KIR Hari','Document Status']
            st.dataframe(f[columns],use_container_width=True,hide_index=True,height=440,
                column_config={'plate':'No Polisi','truck_type':'Jenis Unit','model':'Merk/Tipe','vendor':'Vendor','pool':'Pool','driver':'Driver','phone':'No HP','stnk':'STNK Berlaku','kir':'KIR Berlaku','last_km':st.column_config.NumberColumn('KM Terakhir',format='%d'),'Sisa Service KM':st.column_config.NumberColumn('Sisa Service (KM)',format='%d')})
            st.download_button('⬇️ Export Fleet (CSV)',f[columns].to_csv(index=False).encode('utf-8-sig'),'fleet_filtered.csv','text/csv')
    with tab2:
        if i.empty: st.info('Belum ada PPA pada filter ini.')
        else:
            columns=['created_at','plate','stage','driver','trip_destination','fuel','result','verification','verifier','verify_note','id']
            st.dataframe(i[columns],use_container_width=True,hide_index=True,height=440)
            st.download_button('⬇️ Export PPA (CSV)',i[columns].to_csv(index=False).encode('utf-8-sig'),'ppa_filtered.csv','text/csv')
    with tab3:
        if k.empty: st.info('Belum ada laporan KM pada filter ini.')
        else:
            columns=['created_at','plate','driver','start_km','end_km','distance','destination','fuel_liters','photo']
            st.dataframe(k[columns],use_container_width=True,hide_index=True,height=440)
            st.download_button('⬇️ Export KM (CSV)',k[columns].to_csv(index=False).encode('utf-8-sig'),'km_filtered.csv','text/csv')
    with tab4:
        if not f.empty:
            alerts=f[(f['Service Status']!='Normal') | (f['Document Status'].isin(['Expired','Due Soon','Unknown']))]
            st.markdown('**Unit perlu perhatian**')
            st.dataframe(alerts[['plate','driver','vendor','pool','Sisa Service KM','Service Status','Sisa STNK Hari','Sisa KIR Hari','Document Status']],hide_index=True,use_container_width=True,height=320)
        st.markdown('**Inspeksi bermasalah / belum diverifikasi**')
        if not i.empty:
            attention=i[(i['result']=='Ada Masalah') | (i['verification']=='Menunggu')]
            st.dataframe(attention[['created_at','plate','stage','driver','result','verification']],hide_index=True,use_container_width=True,height=280)
        else: st.info('Tidak ada inspeksi untuk ditampilkan.')
    st.caption('Sumber: database SQLite aplikasi saat ini. KPI inspeksi dan KM mengikuti filter periode; status armada/dokumen menunjukkan kondisi master saat ini. Data diperbarui saat halaman dijalankan ulang.')

def fleet_url(plate, base):
    return base.rstrip('/') + '/?unit=' + quote(plate, safe='')


def master():
    hero('FLEET / MASTER DATA','Master Fleet','Kelola kendaraan dan generate QR Driver Portal secara otomatis setiap unit disimpan.')
    st.caption('Setiap unit yang disimpan otomatis memiliki QR Code yang mengarah ke Driver Portal.')
    base=st.text_input('URL aplikasi untuk QR (atur sekali sebelum cetak)',
        value=os.getenv('FLEET_PUBLIC_URL','http://localhost:8501'),
        help='Untuk driver via HP, gunakan URL HTTPS hasil deployment, bukan localhost.')
    with st.expander('Tambah / perbarui armada',expanded=True):
        with st.form('unit'):
            plate=st.text_input('No Polisi *').upper().strip()
            a,b=st.columns(2)
            truck=a.text_input('Jenis unit'); model=b.text_input('Merk / Tipe')
            year=a.number_input('Tahun',min_value=1980,max_value=2100,value=2024)
            vendor=b.text_input('Vendor'); pool=a.text_input('Pool'); driver=b.text_input('Driver')
            phone=a.text_input('No HP Driver'); stnk=b.date_input('STNK Berlaku',value=date.today()+timedelta(days=365))
            kir=a.date_input('KIR Berlaku',value=date.today()+timedelta(days=180))
            interval=b.number_input('Interval Service KM',min_value=1,value=10000)
            last_service=a.number_input('KM Service Terakhir',min_value=0,value=0)
            last_km=b.number_input('KM Terakhir',min_value=0,value=0)
            ok=st.form_submit_button('Simpan Unit + Generate QR',type='primary')
        if ok:
            if not plate: st.error('No Polisi wajib diisi.')
            else:
                with conn() as c:
                    c.execute("""INSERT INTO fleet VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?) ON CONFLICT(plate) DO UPDATE SET truck_type=excluded.truck_type,model=excluded.model,year=excluded.year,vendor=excluded.vendor,pool=excluded.pool,driver=excluded.driver,phone=excluded.phone,stnk=excluded.stnk,kir=excluded.kir,service_interval=excluded.service_interval,last_service_km=excluded.last_service_km,last_km=excluded.last_km""",(plate,truck,model,year,vendor,pool,driver,phone,str(stnk),str(kir),interval,last_service,last_km))
                st.session_state['new_qr_plate']=plate
                st.success(f'Unit {plate} tersimpan. QR Code otomatis tersedia di bawah.')
    fleet=read('SELECT * FROM fleet ORDER BY plate')
    if fleet.empty:
        st.info('Belum ada data kendaraan.')
        return
    st.subheader('Master Fleet + QR Code')
    st.dataframe(fleet,hide_index=True,use_container_width=True)
    selected=st.selectbox('Lihat / download QR unit',fleet.plate.tolist(),
        index=fleet.plate.tolist().index(st.session_state['new_qr_plate']) if st.session_state.get('new_qr_plate') in fleet.plate.tolist() else 0)
    if not (base.startswith('https://') or base.startswith('http://')):
        st.error('URL aplikasi harus diawali https:// atau http://')
        return
    url=fleet_url(selected,base)
    a,b=st.columns([1,2])
    with a:
        st.image(qr_png(url),width=220)
        st.download_button('⬇️ Download QR '+selected,qr_png(url),
            file_name='QR_'+selected.replace(' ','_')+'.png',mime='image/png')
    with b:
        st.write('**No Polisi:**',selected)
        st.write('**Link Driver Portal:**')
        st.code(url)
        st.caption('QR dibuat otomatis dari nomor polisi + URL aplikasi. Jika URL deployment berubah, QR harus dicetak ulang.')
        if 'localhost' in base or '127.0.0.1' in base:
            st.warning('QR localhost hanya untuk uji coba di komputer server, tidak untuk HP driver di internet.')

def inspections_page():
    hero('QUALITY & SAFETY','Inspeksi & Verifikasi','Review checklist, foto, temuan kerusakan dan keputusan supervisor.')
    data=read('SELECT * FROM inspections ORDER BY created_at DESC')
    if data.empty: st.info('Belum ada PPA.'); return
    filter_plate=st.selectbox('Filter Unit',['Semua']+sorted(data.plate.unique().tolist()))
    if filter_plate!='Semua': data=data[data.plate==filter_plate]
    st.dataframe(data[['id','plate','stage','created_at','driver','result','verification','verifier']],hide_index=True,use_container_width=True)
    labels={f"{r['plate']} | {r['stage']} | {r['created_at']} | {r['id'][:8]}":r['id']+'|'+r['stage'] for _,r in data.iterrows()}
    label=st.selectbox('Pilih inspeksi',list(labels)); selected_id,stage=labels[label].split('|')
    r=data[(data.id==selected_id)&(data.stage==stage)].iloc[0]
    st.write('**Hasil:**',status_badge(r['result']))
    checks=json.loads(r['checks']); notes=json.loads(r['notes'])
    st.dataframe(pd.DataFrame([{'Komponen':k,'Hasil':v,'Catatan':notes.get(k,'')} for k,v in checks.items()]),hide_index=True,use_container_width=True)
    for k,filename in json.loads(r['photos']).items():
        with st.expander('📷 '+k):
            path=PHOTO/filename
            if path.exists(): st.image(str(path),use_container_width=True)
            else: st.warning('Foto tidak ditemukan.')
    st.caption(f"Tanda tangan elektronik (nama): {r['signature_name']} | {r['created_at']}")
    with st.form('verify'):
        decision=st.selectbox('Keputusan',['Disetujui','Ditolak'])
        note=st.text_area('Catatan supervisor'); submit=st.form_submit_button('Simpan Verifikasi',type='primary')
    if submit:
        with conn() as c: c.execute('UPDATE inspections SET verification=?,verifier=?,verified_at=?,verify_note=? WHERE id=? AND stage=?',(decision,st.session_state.user,now(),note,selected_id,stage))
        st.success('Verifikasi tersimpan.'); st.rerun()

def km_page():
    hero('UTILIZATION','Monitoring Kilometer','Pantau pemakaian armada, jarak tempuh dan bukti odometer.')
    df=read('SELECT * FROM km_logs ORDER BY created_at DESC')
    st.dataframe(df.drop(columns=['photo']) if not df.empty else df,hide_index=True,use_container_width=True)
    if not df.empty:
        labels={f"{r['plate']} | {r['created_at']}":r['photo'] for _,r in df.iterrows()}
        pick=st.selectbox('Lihat foto odometer',list(labels))
        p=PHOTO/labels[pick]
        if p.exists(): st.image(str(p),width=420)

def qr_page():
    hero('DRIVER ACCESS','QR Unit','Cetak QR per kendaraan untuk membuka formulir driver.')
    base=st.text_input('URL aplikasi yang sudah dipublish',value=os.getenv('FLEET_PUBLIC_URL',''),placeholder='https://nama-app.streamlit.app')
    fleet=read('SELECT plate,truck_type FROM fleet ORDER BY plate')
    if not base.strip(): st.warning('Isi URL publik aplikasi terlebih dahulu.'); return
    for _,r in fleet.iterrows():
        url=fleet_url(r['plate'],base)
        st.markdown(f"**{r['plate']}** • {r['truck_type']}")
        st.image(qr_png(url),width=180); st.code(url)
        st.download_button('Unduh QR '+r['plate'],qr_png(url),file_name='QR_'+r['plate'].replace(' ','_')+'.png',mime='image/png',key=r['plate'])

def export():
    hero('DATA MANAGEMENT','Export Excel','Unduh laporan lengkap dengan kolom yang bisa langsung dianalisis di Excel.')
    fleet=read('SELECT * FROM fleet ORDER BY plate')
    inspections=read('SELECT * FROM inspections ORDER BY created_at DESC')
    km=read('SELECT * FROM km_logs ORDER BY created_at DESC')
    st.info(f"Data tersedia: {len(fleet)} armada, {len(inspections)} tahap PPA, {len(km)} laporan KM.")
    st.caption('Ekspor mengambil seluruh data SQLite yang tersimpan di server aplikasi ini, bukan data dari laptop/server lain.')
    names={'plate':'No Polisi','truck_type':'Jenis Unit','model':'Merk Tipe','year':'Tahun','vendor':'Vendor','pool':'Pool','driver':'Driver','phone':'No HP Driver','stnk':'STNK Berlaku','kir':'KIR Berlaku','service_interval':'Interval Service KM','last_service_km':'KM Service Terakhir','last_km':'KM Terakhir','created_at':'Waktu','stage':'Tahap','trip_destination':'Tujuan','trailer':'Plat Trailer','nik':'NIK','fuel':'Level BBM','result':'Hasil PPA','verification':'Verifikasi','verifier':'Verifikator','verified_at':'Waktu Verifikasi','verify_note':'Catatan Verifikasi','signature_name':'Tanda Tangan (Nama)','start_km':'KM Awal','end_km':'KM Akhir','distance':'Jarak Tempuh','destination':'Tujuan','fuel_liters':'BBM Liter','photo':'Foto Odometer'}
    fleet_out=fleet.rename(columns=names)
    km_out=km.rename(columns=names)
    detail=[]
    for _,r in inspections.iterrows():
        row={k:r[k] for k in inspections.columns if k not in ('checks','notes','photos','declarations')}
        try: checks=json.loads(r['checks'] or '{}')
        except (ValueError,TypeError): checks={}
        try: notes=json.loads(r['notes'] or '{}')
        except (ValueError,TypeError): notes={}
        try: photos=json.loads(r['photos'] or '{}')
        except (ValueError,TypeError): photos={}
        row['Deklarasi Disetujui']='Ya' if r['declarations'] else 'Tidak'
        row['Jumlah Rusak']=sum(v=='Rusak' for v in checks.values())
        for ix,item in enumerate(ITEMS,1):
            row[f'Item {ix:02d} - {item}']=checks.get(item,'')
            row[f'Catatan {ix:02d}']=notes.get(item,'')
        for label in PHOTOS:
            row['Foto '+label]=photos.get(label,'')
        detail.append(row)
    ppa_out=pd.DataFrame(detail).rename(columns=names)
    if ppa_out.empty:
        ppa_out=pd.DataFrame(columns=['ID','No Polisi','Tahap','Waktu','Driver','Hasil PPA','Verifikasi'])
    st.markdown('### Preview data yang akan diekspor')
    tabs=st.tabs(['Master Fleet','PPA Detail','KM Log'])
    for tab,df in zip(tabs,[fleet_out,ppa_out,km_out]):
        with tab:
            st.dataframe(df,hide_index=True,use_container_width=True,height=320)
    output=io.BytesIO()
    with pd.ExcelWriter(output,engine='openpyxl') as writer:
        for name,df in [('Master Fleet',fleet_out),('PPA Detail',ppa_out),('KM Log',km_out)]:
            safe=df.copy()
            for col in safe.select_dtypes(include=['object','string']).columns:
                safe[col]=safe[col].map(lambda v: "'"+v if isinstance(v,str) and v.startswith(('=','+','-','@')) else v)
            safe.to_excel(writer,sheet_name=name,index=False)
            ws=writer.sheets[name]
            ws.freeze_panes='A2'
            ws.auto_filter.ref=ws.dimensions
            from openpyxl.styles import PatternFill,Font,Alignment
            for cell in ws[1]:
                cell.fill=PatternFill('solid',fgColor='FFCC00')
                cell.font=Font(bold=True,color='172234')
                cell.alignment=Alignment(wrap_text=True)
            from openpyxl.utils import get_column_letter
            for idx,col in enumerate(safe.columns,1):
                ws.column_dimensions[get_column_letter(idx)].width=min(34,max(13,len(str(col))+2))
    st.download_button('⬇️ Download Full Fleet Report (.xlsx)',output.getvalue(),
        file_name='Fleet_Full_Report_'+datetime.now(TZ).strftime('%Y%m%d_%H%M')+'.xlsx',
        mime='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',type='primary')
    st.warning('Kolom foto berisi nama file di server, bukan gambar yang tertanam. Backup foto tetap harus mencakup folder fleet_data/photos. Jika hasil kosong, pastikan aplikasi membaca database fleet_data/fleet.db yang benar.')

def main():
    apply_theme()
    init()
    params=st.query_params
    if 'unit' in params:
        driver_portal(str(params['unit']).strip().upper()); return
    if 'user' not in st.session_state: login(); return
    with st.sidebar:
        st.markdown('### 🚚 FLEET CONTROL')
        st.caption('Operations workspace')
        st.caption('Login: '+st.session_state.user)
        st.divider()
        page=st.radio('Navigasi',['Dashboard','Master Fleet','Inspeksi PPA','Monitoring KM','QR Unit','Export / Backup'])
        if st.button('Keluar'):
            st.session_state.pop('user',None); st.session_state.pop('role',None); st.rerun()
    {'Dashboard':dashboard,'Master Fleet':master,'Inspeksi PPA':inspections_page,'Monitoring KM':km_page,'QR Unit':qr_page,'Export / Backup':export}[page]()

if __name__=='__main__': main()
