import streamlit as st
import pandas as pd
import gspread
from google.oauth2.service_account import Credentials
from datetime import datetime, date

st.set_page_config(page_title="El Jardín del Mate - Gestión", page_icon="🌿", layout="wide")


def verificar_acceso():
    if st.session_state.get("autenticado", False):
        return True
    st.title("🔒 Acceso Privado - El Jardín del Mate")
    clave = st.text_input("Ingresá la contraseña para continuar:", type="password")
    if st.button("Ingresar", type="primary"):
        if clave == st.secrets["password"]:
            st.session_state["autenticado"] = True
            st.rerun()
        else:
            st.error("Contraseña incorrecta.")
    return False


if not verificar_acceso():
    st.stop()


@st.cache_resource
def conectar_sheets():
    scopes = [
        "https://www.googleapis.com/auth/spreadsheets",
        "https://www.googleapis.com/auth/drive",
    ]
    creds = Credentials.from_service_account_info(
        st.secrets["gcp_service_account"], scopes=scopes
    )
    cliente = gspread.authorize(creds)
    return cliente.open("Gestion_Caja")


try:
    libro = conectar_sheets()
    hoja_mov = libro.worksheet("Movimientos")
    hoja_costos = libro.worksheet("Costos")
except Exception as e:
    st.error(
        f"Error al conectar con Google Sheets. Verificá que la planilla 'Gestion_Caja' exista y esté compartida. Detalle: {e}"
    )
    st.stop()

ENCABEZADOS_MOV = [
    "ID",
    "Fecha",
    "Hora",
    "Tipo",
    "Producto",
    "Presentacion",
    "Cantidad",
    "Monto",
    "Canal",
    "Medio_Pago",
    "Detalle_Proveedor",
]
ENCABEZADOS_COSTOS = ["ID", "Producto", "Costo", "Proveedor", "Actualizado"]

if not hoja_mov.row_values(1):
    hoja_mov.append_row(ENCABEZADOS_MOV)
if not hoja_costos.row_values(1):
    hoja_costos.append_row(ENCABEZADOS_COSTOS)


def cargar_df(hoja, columnas):
    datos = hoja.get_all_records()
    if not datos:
        return pd.DataFrame(columns=columnas)
    df = pd.DataFrame(datos)
    for col in columnas:
        if col not in df.columns:
            df[col] = ""
    return df


st.title("🌿 Control de Caja, Ventas y Costos")

tab1, tab2, tab3 = st.tabs([
    "💰 Registrar Movimiento",
    "📊 Resumen Diario y Mensual",
    "🏷️ Costos y Proveedores",
])

PRODUCTOS_LISTA = [
    "Mix Matero",
    "Mix Coco",
    "Mix Digestivo",
    "Mix Dulce",
    "Mix Energético",
    "Super Mate",
    "Mix Detox",
    "Super Cítrico",
    "Rueda de 6 sabores",
    "Otro (especificar)",
]

PRESENTACIONES_LISTA = [
    "Bolsa 10x15",
    "Bolsa 10x20",
    "Pote 250cc",
    "Pote 350cc",
    "Tira x 5 bolsas",
    "Rueda",
    "Suelto / Granel",
    "No aplica (Gasto/Insumo)",
]

with tab1:
    st.subheader("Cargar Entrada (Venta) o Salida (Gasto)")

    col_t1, col_t2 = st.columns(2)
    with col_t1:
        tipo = st.selectbox("Tipo de movimiento", ["Entrada (Venta)", "Salida / Gasto"])
        fecha_mov = st.date_input("Fecha", value=date.today())
    with col_t2:
        medio_pago = st.selectbox(
            "Medio de pago", ["Efectivo", "Transferencia / Mercado Pago"]
        )
        canal = st.selectbox(
            "Canal / Origen",
            [
                "Venta Directa / Minorista",
                "Mayorista / Comercio",
                "Compra Insumos / Gasto Operativo",
            ],
        )

    st.divider()

    col_p1, col_p2, col_p3 = st.columns(3)
    with col_p1:
        prod_sel = st.selectbox("Producto / Mix", PRODUCTOS_LISTA)
        prod_otro = ""
        if prod_sel == "Otro (especificar)":
            prod_otro = st.text_input("Especificar producto o hierba (ej: Cedrón puro):")
    with col_p2:
        presentacion = st.selectbox("Presentación / Envase", PRESENTACIONES_LISTA)
        cantidad = st.number_input("Cantidad (unidades)", min_value=0, step=1, value=1)
    with col_p3:
        monto = st.number_input("Monto Total ($)", min_value=0.0, step=100.0, format="%.2f")
        detalle = st.text_input("Cliente / Proveedor / Nota (opcional)")

    if st.button("Guardar Movimiento", type="primary", use_container_width=True):
        producto_final = (
            prod_otro.strip() if prod_sel == "Otro (especificar)" else prod_sel
        )
        if prod_sel == "Otro (especificar)" and not producto_final:
            st.warning(
                "Por favor, escribí el nombre del producto en el campo 'Especificar'."
            )
        elif monto <= 0:
            st.warning("El monto debe ser mayor a $0.")
        else:
            df_actual = cargar_df(hoja_mov, ENCABEZADOS_MOV)
            nuevo_id = (
                int(df_actual["ID"].max()) + 1
                if not df_actual.empty
                and pd.to_numeric(df_actual["ID"], errors="coerce").notna().any()
                else 1
            )
            hora_actual = datetime.now().strftime("%H:%M")
            fila = [
                nuevo_id,
                fecha_mov.strftime("%Y-%m-%d"),
                hora_actual,
                tipo,
                producto_final,
                presentacion,
                int(cantidad),
                float(monto),
                canal,
                medio_pago,
                detalle,
            ]
            hoja_mov.append_row(fila)
            st.success(
                f"✅ Registrado: {tipo} | {producto_final} ({cantidad} u.) por ${monto:,.2f}"
            )

with tab2:
    df_mov = cargar_df(hoja_mov, ENCABEZADOS_MOV)

    if df_mov.empty:
        st.info(
            "Todavía no hay movimientos cargados. Registrá el primero en la pestaña 'Registrar Movimiento'."
        )
    else:
        df_mov["Monto"] = pd.to_numeric(df_mov["Monto"], errors="coerce").fillna(0.0)
        df_mov["Cantidad"] = (
            pd.to_numeric(df_mov["Cantidad"], errors="coerce").fillna(0).astype(int)
        )
        df_mov["Fecha_dt"] = pd.to_datetime(df_mov["Fecha"], errors="coerce")

        st.subheader("📅 Resumen por Día")
        fecha_consulta = st.date_input(
            "Seleccionar día a consultar:", value=date.today(), key="filtro_dia"
        )
        str_fecha = fecha_consulta.strftime("%Y-%m-%d")
        df_dia = df_mov[df_mov["Fecha"] == str_fecha]

        ent_dia = df_dia[df_dia["Tipo"] == "Entrada (Venta)"]["Monto"].sum()
        sal_dia = df_dia[df_dia["Tipo"] == "Salida / Gasto"]["Monto"].sum()
        neto_dia = ent_dia - sal_dia
        unid_dia = df_dia[df_dia["Tipo"] == "Entrada (Venta)"]["Cantidad"].sum()

        d1, d2, d3, d4 = st.columns(4)
        d1.metric("Entradas del Día", f"${ent_dia:,.2f}")
        d2.metric("Salidas del Día", f"${sal_dia:,.2f}")
        d3.metric("Balance del Día", f"${neto_dia:,.2f}")
        d4.metric("Unidades Vendidas", f"{unid_dia} u.")

        if not df_dia.empty:
            with st.expander(f"Ver movimientos detallados del {str_fecha}", expanded=True):
                st.dataframe(
                    df_dia[ENCABEZADOS_MOV].sort_values(by="ID", ascending=False),
                    use_container_width=True,
                    hide_index=True,
                )

        st.divider()

        st.subheader("📆 Resumen Mensual y Ranking de Productos")
        df_mov["Mes"] = df_mov["Fecha_dt"].dt.strftime("%Y-%m")
        meses_disponibles = sorted(df_mov["Mes"].dropna().unique().tolist(), reverse=True)

        if meses_disponibles:
            mes_sel = st.selectbox("Seleccionar Mes (Año-Mes):", meses_disponibles)
            df_mes = df_mov[df_mov["Mes"] == mes_sel]

            ent_mes = df_mes[df_mes["Tipo"] == "Entrada (Venta)"]["Monto"].sum()
            sal_mes = df_mes[df_mes["Tipo"] == "Salida / Gasto"]["Monto"].sum()
            neto_mes = ent_mes - sal_mes

            efec_mes = (
                df_mes[
                    (df_mes["Tipo"] == "Entrada (Venta)")
                    & (df_mes["Medio_Pago"] == "Efectivo")
                ]["Monto"].sum()
                - df_mes[
                    (df_mes["Tipo"] == "Salida / Gasto")
                    & (df_mes["Medio_Pago"] == "Efectivo")
                ]["Monto"].sum()
            )
            dig_mes = (
                df_mes[
                    (df_mes["Tipo"] == "Entrada (Venta)")
                    & (df_mes["Medio_Pago"] == "Transferencia / Mercado Pago")
                ]["Monto"].sum()
                - df_mes[
                    (df_mes["Tipo"] == "Salida / Gasto")
                    & (df_mes["Medio_Pago"] == "Transferencia / Mercado Pago")
                ]["Monto"].sum()
            )

            m1, m2, m3 = st.columns(3)
            m1.metric("Ventas / Entradas del Mes", f"${ent_mes:,.2f}")
            m2.metric("Gastos / Salidas del Mes", f"${sal_mes:,.2f}")
            m3.metric("Ganancia Neta del Mes", f"${neto_mes:,.2f}")

            c_caja1, c_caja2 = st.columns(2)
            c_caja1.info(f"💵 **Saldo en Efectivo (Mes):** ${efec_mes:,.2f}")
            c_caja2.info(f"📱 **Saldo en Transferencia / MP (Mes):** ${dig_mes:,.2f}")

            df_ventas_mes = df_mes[df_mes["Tipo"] == "Entrada (Venta)"]
            if not df_ventas_mes.empty:
                st.markdown("**🏆 Unidades vendidas por Producto y Presentación en el mes:**")
                ranking = (
                    df_ventas_mes.groupby(["Producto", "Presentacion"], as_index=False)
                    .agg(Unidades=("Cantidad", "sum"), Facturacion=("Monto", "sum"))
                    .sort_values(by="Unidades", ascending=False)
                )
                st.dataframe(ranking, use_container_width=True, hide_index=True)

        st.divider()

        st.subheader("📋 Historial Completo y Gestión")
        df_ordenado = df_mov[ENCABEZADOS_MOV].sort_values(by="ID", ascending=False)
        st.dataframe(df_ordenado, use_container_width=True, hide_index=True)

        csv_data = df_ordenado.to_csv(index=False).encode("utf-8")
        st.download_button(
            label="📥 Descargar todo el historial en Excel (CSV)",
            data=csv_data,
            file_name=f"respaldo_jardin_del_mate_{date.today()}.csv",
            mime="text/csv",
        )

        with st.expander("🗑️ Eliminar un movimiento cargado por error"):
            opciones_mov = {
                f"ID #{row['ID']} | {row['Fecha']} | {row['Tipo']} | {row['Producto']} ({row['Cantidad']} u.) - ${row['Monto']:,.2f}": row[
                    "ID"
                ]
                for _, row in df_ordenado.iterrows()
            }
            sel_mov = st.selectbox(
                "Seleccioná el registro a eliminar:", list(opciones_mov.keys())
            )
            if st.button("Confirmar eliminación", type="primary"):
                id_borrar = opciones_mov[sel_mov]
                celda = hoja_mov.find(str(id_borrar), in_column=1)
                if celda:
                    hoja_mov.delete_rows(celda.row)
                    st.success("Registro eliminado.")
                    st.rerun()

with tab3:
    st.subheader("Actualizar o Cargar Costo de Insumo / Producto")
    with st.form("form_costos", clear_on_submit=True):
        cc1, cc2, cc3 = st.columns(3)
        with cc1:
            prod_c = st.text_input("Insumo / Producto (ej: Cedrón x kg, Bolsa 10x15)")
        with cc2:
            costo_val = st.number_input(
                "Costo Unitario ($)", min_value=0.0, step=50.0, format="%.2f"
            )
        with cc3:
            prov_c = st.text_input("Proveedor")

        if st.form_submit_button("Guardar / Actualizar Costo", type="primary"):
            if prod_c and costo_val > 0:
                df_c = cargar_df(hoja_costos, ENCABEZADOS_COSTOS)
                fecha_act = date.today().strftime("%Y-%m-%d")

                existe_idx = None
                if not df_c.empty:
                    filtro = df_c[
                        (df_c["Producto"].str.lower() == prod_c.strip().lower())
                        & (df_c["Proveedor"].str.lower() == prov_c.strip().lower())
                    ]
                    if not filtro.empty:
                        existe_idx = filtro.iloc[0]["ID"]

                if existe_idx is not None:
                    celda_c = hoja_costos.find(str(existe_idx), in_column=1)
                    if celda_c:
                        hoja_costos.update_cell(celda_c.row, 3, float(costo_val))
                        hoja_costos.update_cell(celda_c.row, 5, fecha_act)
                else:
                    nuevo_id_c = (
                        int(df_c["ID"].max()) + 1
                        if not df_c.empty
                        and pd.to_numeric(df_c["ID"], errors="coerce").notna().any()
                        else 1
                    )
                    hoja_costos.append_row([
                        nuevo_id_c,
                        prod_c.strip(),
                        float(costo_val),
                        prov_c.strip(),
                        fecha_act,
                    ])

                st.success(f"✅ Costo de '{prod_c}' guardado correctamente.")
                st.rerun()

    st.divider()
    st.subheader("Lista de Costos Vigentes")
    df_costos = cargar_df(hoja_costos, ENCABEZADOS_COSTOS)
    if not df_costos.empty:
        buscar = st.text_input("🔍 Filtrar por insumo o proveedor:")
        df_c_mostrar = df_costos.copy()
        if buscar:
            df_c_mostrar = df_c_mostrar[
                df_c_mostrar["Producto"].astype(str).str.contains(buscar, case=False, na=False)
                | df_c_mostrar["Proveedor"]
                .astype(str)
                .str.contains(buscar, case=False, na=False)
            ]
        st.dataframe(
            df_c_mostrar[["Producto", "Costo", "Proveedor", "Actualizado"]],
            use_container_width=True,
            hide_index=True,
        )

        with st.expander("🗑️ Eliminar un costo cargado por error"):
            opciones_c = {
                f"ID #{row['ID']} | {row['Producto']} (${row['Costo']}) - {row['Proveedor']}": row[
                    "ID"
                ]
                for _, row in df_costos.iterrows()
            }
            sel_c = st.selectbox("Seleccioná el costo a borrar:", list(opciones_c.keys()))
            if st.button("Eliminar costo", type="primary"):
                celda_del = hoja_costos.find(str(opciones_c[sel_c]), in_column=1)
                if celda_del:
                    hoja_costos.delete_rows(celda_del.row)
                    st.rerun()
    else:
        st.info("Todavía no cargaste ningún costo.")
