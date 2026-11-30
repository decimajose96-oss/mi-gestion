import streamlit as st
import sqlite3
import pandas as pd
from datetime import datetime

st.set_page_config(page_title="Gestión de Caja y Proveedores", layout="wide")

conn = sqlite3.connect("gestion.db", check_same_thread=False)
c = conn.cursor()

c.execute('''CREATE TABLE IF NOT EXISTS movimientos (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    fecha TEXT,
    tipo TEXT,
    concepto TEXT,
    monto REAL,
    proveedor TEXT
)''')

c.execute('''CREATE TABLE IF NOT EXISTS costos (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    producto TEXT,
    costo REAL,
    proveedor TEXT,
    ultima_actualizacion TEXT
)''')
conn.commit()

st.title("📊 Control de Caja, Costos y Proveedores")

tab1, tab2, tab3 = st.tabs(["💰 Movimientos (Entradas/Salidas)", "🏷️ Costos Actualizados", "📋 Resumen y Historial"])

with tab1:
    st.subheader("Registrar Movimiento")
    with st.form("form_movimiento", clear_on_submit=True):
        col1, col2 = st.columns(2)
        with col1:
            tipo = st.selectbox("Tipo de movimiento", ["Entrada", "Salida / Gasto"])
            concepto = st.text_input("Concepto / Descripción")
        with col2:
            monto = st.number_input("Monto ($)", min_value=0.0, step=100.0, format="%.2f")
            proveedor = st.text_input("Proveedor (opcional)")
        
        submitted = st.form_submit_button("Guardar Movimiento")
        if submitted and concepto and monto > 0:
            fecha_actual = datetime.now().strftime("%Y-%m-%d %H:%M")
            c.execute("INSERT INTO movimientos (fecha, tipo, concepto, monto, proveedor) VALUES (?, ?, ?, ?, ?)",
                      (fecha_actual, tipo, concepto, monto, proveedor))
            conn.commit()
            st.success("✅ Movimiento registrado correctamente.")

with tab2:
    st.subheader("Actualizar o Cargar Costo de Producto")
    with st.form("form_costos", clear_on_submit=True):
        col1, col2, col3 = st.columns(3)
        with col1:
            prod = st.text_input("Producto / Insumo")
        with col2:
            costo_val = st.number_input("Costo Unitario ($)", min_value=0.0, step=50.0, format="%.2f")
        with col3:
            prov_costo = st.text_input("Proveedor")
            
        btn_costo = st.form_submit_button("Guardar / Actualizar Costo")
        if btn_costo and prod and costo_val > 0:
            fecha_act = datetime.now().strftime("%Y-%m-%d")
            c.execute("SELECT id FROM costos WHERE LOWER(producto)=LOWER(?) AND LOWER(proveedor)=LOWER(?)", (prod, prov_costo))
            existe = c.fetchone()
            if existe:
                c.execute("UPDATE costos SET costo=?, ultima_actualizacion=? WHERE id=?", (costo_val, fecha_act, existe[0]))
            else:
                c.execute("INSERT INTO costos (producto, costo, proveedor, ultima_actualizacion) VALUES (?, ?, ?, ?)",
                          (prod, costo_val, prov_costo, fecha_act))
            conn.commit()
            st.success(f"✅ Costo de '{prod}' guardado.")

    st.divider()
    st.subheader("Lista de Costos Vigentes")
    df_costos = pd.read_sql_query("SELECT producto AS Producto, costo AS Costo, proveedor AS Proveedor, ultima_actualizacion AS Actualizado FROM costos ORDER BY producto", conn)
    if not df_costos.empty:
        buscar = st.text_input("🔍 Filtrar por producto o proveedor:")
        if buscar:
            df_costos = df_costos[
                df_costos["Producto"].str.contains(buscar, case=False, na=False) |
                df_costos["Proveedor"].str.contains(buscar, case=False, na=False)
            ]
        st.dataframe(df_costos, use_container_width=True, hide_index=True)
    else:
        st.info("Todavía no cargaste ningún costo.")

with tab3:
    df_mov = pd.read_sql_query("SELECT fecha AS Fecha, tipo AS Tipo, concepto AS Concepto, monto AS Monto, proveedor AS Proveedor FROM movimientos ORDER BY id DESC", conn)
    if not df_mov.empty:
        entradas = df_mov[df_mov["Tipo"] == "Entrada"]["Monto"].sum()
        salidas = df_mov[df_mov["Tipo"] == "Salida / Gasto"]["Monto"].sum()
        saldo = entradas - salidas

        m1, m2, m3 = st.columns(3)
        m1.metric("Entradas Totales", f"")
        m2.metric("Salidas / Gastos", f"")
        m3.metric("Saldo Actual", f"")

        st.divider()
        st.dataframe(df_mov, use_container_width=True, hide_index=True)
    else:
        st.info("Aún no hay movimientos registrados.")
