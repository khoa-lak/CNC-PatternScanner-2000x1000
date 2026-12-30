# Danh Sách Cắt Nhôm, Vật Tư & Part In 3D — Bản Demo `500×500 mm` (Full Nhôm `2020`)

> **Mô hình 3D hoàn chỉnh (0 va chạm tĩnh & động — đã kiểm chứng FreeCAD 1.1):**
> - File FreeCAD gốc (đầy đủ màu & 2 cụm đầu quét Hide/Show): [xy_pattern_scanner_500x500.FCStd](file:///c:/Users/KhoaAnh/OneDrive/Desktop/GitHub/CNC-Machine/CNC-PatternScanner-2000x1000/freecad_3d_model_500x500/xy_pattern_scanner_500x500.FCStd)
> - File STEP trao đổi CAD: [xy_pattern_scanner_500x500.step](file:///c:/Users/KhoaAnh/OneDrive/Desktop/GitHub/CNC-Machine/CNC-PatternScanner-2000x1000/freecad_3d_model_500x500/xy_pattern_scanner_500x500.step)
> - Script dựng tham số: [build_xy_scanner_500x500.py](file:///c:/Users/KhoaAnh/OneDrive/Desktop/GitHub/CNC-Machine/CNC-PatternScanner-2000x1000/freecad_3d_model_500x500/build_xy_scanner_500x500.py)
> - Manifest & BOM JSON: [assembly_manifest_500x500.json](file:///c:/Users/KhoaAnh/OneDrive/Desktop/GitHub/CNC-Machine/CNC-PatternScanner-2000x1000/freecad_3d_model_500x500/assembly_manifest_500x500.json)

---

## 1. Thông Số Kỹ Thuật Bản Demo `500×500`

| Thông số | Giá trị |
| :--- | :--- |
| **Hệ nhôm định hình** | Full **`2020`** (`20 × 20 mm`, rãnh T 6mm) |
| **Kích thước khung nhôm cắt** | **`500 × 500 mm`** (5 thanh × `500 mm` = **`2.50 m`** tổng, không cần pad nối) |
| **Phủ bì khung bare** | `500 (X) × 540.2 (Y) mm` (`Y = -20.1 .. 520.1 mm`) |
| **Phủ bì bàn đỡ đề xuất** | `750 × 720 × 18 mm` (mặt bàn đen/tối mờ chống lóa) |
| **Hành trình cơ khí thực** | **`X = 159.4 mm`** (`170.3 .. 329.7`) × **`Y = 208.4 mm`** (`145.8 .. 354.2`) |
| **Vùng quét quang học thực (SC3336 `118×66.4mm`)** | **`~277 × 275 mm`** (gần trọn khổ A4) |
| **Vị trí gá công tắc `[KW11-3Z-2]`** | Trực diện (`07`), **5/5** con lăn chạm chuẩn (`X=170.3 / 329.7`, `Y=145.8 / 354.2`) |
| **Kiểm tra va chạm FreeCAD 1.1** | **Tĩnh: `0`** • **Quét động X/Y: `0`** (chỉ 5 điểm chạm con lăn KW11 thiết kế) |

---

## 2. Danh Sách Cắt Thanh Nhôm `2020` & Phụ Kiện Khung

| STT | Tên thanh / phụ kiện | Quy cách cắt / Loại | SL | Ghi chú |
| :---: | :--- | :--- | :---: | :--- |
| 1 | Ray Y trái & phải (`Alu2020_500mm_Y_*`) | `2020` dài **`500 mm`** | **2** | Không cần cắt/nối pad giữa |
| 2 | Thanh ngang trước & sau (`Alu2020_500mm_*_Crossbar`) | `2020` dài **`500 mm`** | **2** | Taro M5 ở 2 đầu mỗi thanh ngang |
| 3 | Dầm X di động (`Alu2020_500mm_X_Gantry_Beam`) | `2020` dài **`500 mm`** | **1** | Gá trên 2 má trượt `02` / `03` tại `Z=117..137` |
| 4 | Ke góc đúc `2020` | COTS `20×20` | **4** | 4 góc trong khung |
| 5 | Bản mã chữ L đáy `2020` | COTS `60×42×4 mm` | **4** | 4 góc dưới khung |
| 6 | **Tổng nhôm `2020`** | — | **2.50 m** | Mua 1 cây 3m cắt dư 500mm |

---

## 3. Dây Đai GT2, Máng Xích & Máng Dẫn Điện

| Hạng mục | Kích thước / Chiều dài | SL | Ghi chú |
| :--- | :--- | :---: | :--- |
| Dây đai răng **GT2 bản 6mm** — Trục Y1 & Y2 | **`~1.35 m`** / sợi | **2** | Tổng ~`2.7 m` (đã cộng phần gập khóa dây rút) |
| Dây đai răng **GT2 bản 6mm** — Trục X | **`~1.00 m`** / sợi | **1** | Mua **1 cuộn `4.0 m` GT2 6mm** là dư |
| Máng xích nhựa trục Y (`18×12.5mm` trong) | Dài xích **`~0.60 m`** (khay nhôm/nhựa **`410 mm`**) | **1** | `half_stroke=295mm`, `R_uốn=33.3mm` |
| Máng xích nhựa trục X (`15×10mm` trong) | Dài xích **`~0.52 m`** (khay **`390 mm`**) | **1** | `half_stroke=255mm`, `R_uốn=9mm` |
| Máng dẫn điện `14×14 mm` (sau + trái + phải) | `588 mm` (sau) + `223 mm` (trái) + `540 mm` (phải) | **1 bộ** | Tổng **`~1.35 m`** |

---

## 4. Danh Sách Part In 3D (Dùng Chung 100% Thư Mục [3d_print_stls_2020](file:///c:/Users/KhoaAnh/OneDrive/Desktop/GitHub/CNC-Machine/CNC-PatternScanner-2000x1000/3d_print_stls_2020))

Bản demo `500×500` **giảm từ `44` xuống chỉ còn `27` chi tiết in** (chọn 1 trong 2 đầu quét **Luckfox RV1106** hoặc **Raspberry Pi 3**):

| STT | File STL (trong `3d_print_stls_2020/`) | SL (2000×1000) | **SL (500×500 Demo)** | Vị trí / Ghi chú |
| :---: | :--- | :---: | :---: | :--- |
| 1 | `01_Support_Foot_2020_SolidBlock_x8.stl` | 8 | **4** | Trái `Y=60, 184` • Phải `Y=60, 440` |
| 2 | `02_Y_Gantry_Carriage_2020_Left_x1.stl` | 1 | **1** | Má trượt Y trái |
| 3 | `03_Y_Gantry_Carriage_2020_Right_x1.stl` | 1 | **1** | Má trượt Y phải |
| 4 | `03B_Y_Drag_Chain_Moving_Bracket_2020_x1.stl` | 1 | **1** | Gá đầu động xích Y |
| 5 | `04A_X_Wheel_Carriage_2020_Plate_x1.stl` | 1 | **1** | Xe trượt trục X |
| 6 | `04D_ScanHead_2Axis_Tilt_Adjuster_x1.stl` | 1 | **1** | Khớp chỉnh vuông góc 2 trục Roll/Pitch |
| 7 | `04E_Luckfox_RV1106_Enclosure_Pad_x1.stl` *(hoặc `04B` cho Pi 3)* | 1 | **1** | Hộp đầu quét (khớp bo thực đang dùng) |
| 8 | `04F_Luckfox_RV1106_Cover_With_3010_Fan_Mount_x1.stl` *(hoặc `04C` cho Pi 3)* | 1 | **1** | Nắp quạt 3010 + thước thủy tròn Ø15 |
| 9 | `05_Step42_Motor_Mount_2020_SolidBlock_x3.stl` | 3 | **3** | 2x Y (`Y1, Y2`) + 1x X |
| 10 | `06_GT2_Idler_Roller_2020_SolidBlock_x3.stl` | 3 | **3** | Taro M5×0.8 trực tiếp (0 khấc đai ốc) |
| 11 | `07_KW11_3Z2_Inline_Switch_Mount_2020_x5.stl` | 5 | **5** | `Y1_Home`, `Y2_Home`, `Y_Max`, `X_Home`, `X_Max` |
| 12 | `08_Drag_Chain_Trough_Support_2020_x6.stl` | 6 | **4** | Trục Y `Y=122, 246` • Trục X `X=150, 350` |
| 13 | `09_2020_Wire_Duct_Clip_x10.stl` | 10 | **2** | Bên phải `Y=190, 310` |
| 14 | `10A_Enclosed_Driver_And_12V_PSU_Box_2020_x1.stl` | 1 | **1** | Hộp điện kín bên trái sau (`Y=270..498`) |
| 15 | `10B_Full_Driver_And_12V_PSU_Vent_Lid_x1.stl` | 1 | **1** | Nắp che hộp điện có khe gió |
| — | **Tổng chi tiết in 3D** | 44 | **27** | Tiết kiệm ~35–40% nhựa & thời gian in |

---

## 5. Vật Tư Truyền Động, Điện & Khai Báo App LAK Studio

- **Cơ khí chuyển động:** `3x` động cơ bước **Step42 (NEMA17)** + `3x` Puly **GT2-20T** lỗ 5mm + `3x` con lăn GT2 không răng + `6x` bạc đạn **F625ZZ** + `12x` bánh xe **V-Wheel POM** + `24x` bạc đạn **625ZZ** + `6x` ống lệch tâm (`Eccentric Spacer`) + `6x` ống trụ thẳng.
- **Công tắc & điện:** `5x` công tắc hành trình **`[KW11-3Z-2]`**, nguồn tổ ong **`12V 10A`**, mạch `LM2576` (`12V->5V`), mạch đệm `ULN2803A`, `3x` đế `A4988`, `Mini 5V MP1584`, `Relay 5V`, vòng `LED Ø66mm`, quạt `3010 5V` (Luckfox) / `4010 5V` (Pi 3).
- **Khai báo trên App LAK Studio (`📐 Khai Báo / Thêm Khổ Máy...`):**
  - Tên máy: `LAK-500-DEMO`
  - **Khổ Bàn / Khung X × Y:** `500 × 500 mm`
  - **Hành trình thực X × Y:** **`159 × 208 mm`** (khớp chính xác vị trí chạm công tắc `KW11-3Z-2` thực tế trên bản demo).
