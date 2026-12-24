---
name: mtnet-cotizador
description: >-
  Motor oficial de cotización y generación de propuestas de MTnet (Excel, Word y Presentación).
  Contiene las reglas de negocio, fórmulas exactas de conversión cambiaria (DOF y cobertura por meses/días USD<->MXN),
  cálculo de márgenes Gross Profit (GP) por categoría de costo, estructura de la plantilla SCJ2926-A01.xlsm,
  y lineamientos de diseño (tipografías Space Grotesk, Inter Tight Light, Aptos y paleta de colores oficial MTnet).
---

# Skill: Motor de Cotización y Propuestas MTnet (`mtnet-cotizador`)

Este *skill* define las reglas matemáticas, financieras y de diseño visual extraídas de los documentos maestros de **MTnet Services**:
1. **Plantilla de Cotización Excel:** `SCJ2926-A01.xlsm` (Hoja `Plantilla-USD` + Hoja `Listas`).
2. **Plantilla de Presentación Ejecutiva:** `plantilla_presentacion.pptx` (Formato 16:9 `13.33" x 7.50"`).
3. **Hoja Membretada Word:** `plantilla_word.docx`.

---

## 1. Reglas de Tipo de Cambio (DOF) y Protección Cambiaria

### 1.1 Parámetros de Control Cambiario (`Currency Control` - Celdas `M7:N12`)
- **Moneda de la propuesta (`Currency`, celda `N3`):** `"USD"` o `"MXN"`.
- **Validez de la oferta (`N4`):** Días naturales de vigencia (ej. `10` días).
  - Fecha de creación (`H7`): `=TODAY()`
  - Fecha de caducidad (`H8`): `=TODAY()+N4`
- **Plazo de crédito (`N5`):** Días de crédito al cliente (ej. `30` días). Si se requiere expresar la protección en meses a partir de días de crédito/proyecto, `N10` representa los **meses proyectados** (por defecto `3` meses, o `CEILING(días/30, 1)` según parametrización).
- **Tipo de Cambio Oficial (`DOF_Actual`, celda `N9`):** Tipo de cambio FIX publicado en el Diario Oficial de la Federación (Banxico).

### 1.2 Fórmulas de Cobertura Cambiaria por Tiempo (`N11` y `N12`)
1. **Costos en USD → Propuesta en MXN (`DLLS-MXN`, celda `N11`):**
   Cuando el costo base está en dólares pero se cotiza en pesos mexicanos, se incrementa el tipo de cambio un **1.115% mensual compuesto** según los meses proyectados (`N10`):
   ```excel
   =N9 * POWER(1.01115, N10)
   ```
   $$\text{TC}_{\text{USD}\to\text{MXN}} = \text{TC}_{\text{DOF}} \times (1.01115)^{\text{Meses}}$$

2. **Costos en MXN → Propuesta en USD (`MXN-DLLS`, celda `N12`):**
   Cuando el costo base está en pesos mexicanos pero la propuesta se emite en dólares, se reduce el divisor cambiario con un factor de **0.991 mensual compuesto** según los meses proyectados (`N10`), lo cual **incrementa el monto en USD** al dividir `Costo_MXN / N12` para proteger el tipo de cambio:
   ```excel
   =N9 * POWER(0.991, N10)
   ```
   $$\text{TC}_{\text{MXN}\to\text{USD}} = \text{TC}_{\text{DOF}} \times (0.991)^{\text{Meses}}$$

---

## 2. Fórmulas de Costo y Precio de Venta por Partida (Filas `26` a `N`)

Cada partida $i$ cuenta con las siguientes columnas:
- `A`: `Index` (`0` = Fila resumen de lote/sección, `1` = Sub-partida).
- `B`: `Partida` (`1`, `1.1`, `1.2`, etc.).
- `C`: `Proveedor` / Marca (ej. `Dell`, `HP`, `Zebra`, `Canon`, `MTnet`).
- `D`: `Descripción` (nombre del modelo y especificaciones técnicas o notas de partida).
- `E`: `Núm. de Parte` (SKU / Modelo).
- `F`: `Cant.` (Cantidad).
- `G`: `Unidad` (`pza`, `srv`, `lote`, `hr`, etc.).
- `H`: `Precio Unitario` (Precio de venta unitario en la moneda de la propuesta).
- `I`: `Monto` (`=F * H`).
- `J`: `Cost Type` (Categoría de costo).
- `K`: `GP` real de la partida (`=IFERROR(($I26-$T26)/$I26, 0)`).
- `O`: `Base Cost (USD)` (Costo unitario de proveedor en dólares).
- `P`: `Base Cost (MXN)` (Costo unitario de proveedor en pesos).
- `Q`: `GP Var (%)` (Ajuste porcentual al margen GP de esa partida).
- `R`: `Cost Var (%)` (Contingencia o variación porcentual sobre el costo de esa partida).
- `S`: `Unit. Cost` convertido a la moneda de la propuesta.
- `T`: `Total Unit. Cost` (`=S * F`).

### 2.1 Costo Unitario Convertido (`Columna S`)
```excel
=IF(Currency="USD", (O26 + P26/$N$12)*(1+R26), (O26*$N$11 + P26)*(1+R26))
```

### 2.2 Márgenes Gross Profit (`GP`) por Categoría (`J15:K21`)
| Categoría (`Cost Type`) | Nombre Definido | Margen GP Default | Descripción |
| :--- | :--- | :---: | :--- |
| `Material` | `GP_Mat` (`K15`) | `20%` (`0.20`) | Costo de materiales / hardware / software |
| `MT Service` | `GP_Serv` (`K16`) | `40%` (`0.40`) | Horas de ingeniería MTnet (Ref: `$45 USD/hr` en `T2`, Cloud `$60 USD/hr` en `T3`) |
| `Inst. Specialized` | `GP_Spec` (`K17`) | `25%` (`0.25`) | Instaladores especializados |
| `Inst. Conduit` | `K18` | `25%` (`0.25`) | Instaladores de tubería / canalización |
| `Inst. SCS` | `GP_Infra` (`K19`) | `50%` (`0.50`) | Instaladores de cableado estructurado |
| `Travel Expenses` | `GP_Trav` (`K20`) | `30%` (`0.30`) | Viáticos MTnet (`T14 = SUM(T7:T12)*T13 + T6`) |
| `Desc. General` | `Disc` (`K21`) | `0%` (`0.00`) | Descuento general autorizado por gerencia |

### 2.3 Precio Unitario de Venta (`Columna H`)
Se calcula mediante **Gross Margin sobre venta** (dividiendo entre `1 - GP - Q`), redondeado a 2 decimales:
```excel
=ROUND((1 - Disc) * $S26 / (1 - XLOOKUP($J26, $J$2:$J$7, $K$15:$K$20) - Q26), 2)
```
$$\text{Precio Unitario}_i = \text{ROUND}\left(\frac{(1 - \text{Desc}) \times \text{CostoUnitario}_i}{1 - \text{GP}_{\text{Categoría}} - \text{GPVar}_i},\; 2\right)$$

### 2.4 Resumen Financiero (`J1:K11`)
- `K2:K7`: Costos totales por categoría (`Material`, `MT Service`, `Inst. Specialized`, `Inst. Conduit`, `Inst. SCS`, `Travel Expenses`).
- `K8` (`SumCost` / Costo Total): `=SUM(K2:K7)`
- `K9` (`Sale` / Subtotal Venta): `=I34` (donde `I34 = SUMIF($A$25:$A$33, 0, $I$25:$I$33)`)
- `K10` (`Profit` / Utilidad): `=Sale - SumCost`
- `K11` (`GP` Global): `=IFERROR(Profit / Sale, 0)`

---

## 3. Identidad Visual, Tipografías y Colores Oficiales MTnet

### 3.1 Paleta de Colores
- **Azul Primario MTnet (Excel & Web):** `#0057FE` / `#0056FF`
- **Azul Eléctrico MTnet (Presentación PPTX):** `#075AFF`
- **Azul Profundo / Subtítulos (PPTX & Excel):** `#002781` / `#034EA2`
- **Azul Marino Oscuro / Texto Principal (Excel & Word):** `#162239` / `#162139` / `#1C2838`
- **Gris Azulado Claro (Filas de sección / fondos suaves):** `#EEF0F5`
- **Gris Pizarra (Pies de página y leyendas):** `#637083`
- **Blanco:** `#FFFFFF`

### 3.2 Tipografías por Formato de Salida
1. **Salida Excel (`.xlsx` / `.xlsm`):**
   - Encabezados principales y títulos de sección: `Space Grotesk` / `Space Grotesk Light` (`14 pt`, `18 pt`, `19 pt`).
   - Cuerpo de tabla, descripciones, costos y términos: `Inter Tight Light` (`11 pt` en descripciones técnicas extensas, `12 pt` en tablas de control, `14 pt` en celdas comerciales y notas).
2. **Salida Word Hoja Membretada (`.docx`):**
   - Fuente general: `Inter Tight Light` (`10 pt` – `11 pt`), color `#162139`, encabezados en negrita.
   - Se conserva intacto el encabezado con logotipo vectorial de MTnet (`MTNET.COM.MX` / `INFO@MTNET.COM.MX`) y el pie de página (`GUADALAJARA | CIUDAD JUÁREZ | CHIHUAHUA | CIUDAD DE MÉXICO`).
3. **Salida Presentación Ejecutiva (`.pptx`):**
   - Fuente general: `Aptos` / `Aptos Display`.
   - Portada con imagen de centro de datos, logotipo `MTnet`, título en blanco (`27.35 pt`) y recuadro azul `#075AFF` en esquina inferior derecha con cliente y fecha.
   - Diapositivas de contenido técnico/arquitectura, tabla de **Inversión Consolidada**, secuencia de implementación y cierre institucional con sedes.
