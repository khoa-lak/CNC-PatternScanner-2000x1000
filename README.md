# CNC-PatternScanner-2000x1000

**Bàn Quét Rập Gỗ CNC Quang Học `2000 x 1000 mm` (FreeCAD 3D + In 3D Nhôm 2040 + Raspberry Pi + Camera 5MP + Step 42 + Cảm biến chữ U EX68xx)**

Hệ thống số hóa biên dạng rập gỗ 2D khổ lớn ngoài thực tế thành file bản vẽ kỹ thuật **`DXF / DWG` tỉ lệ 1:1** (sai số `±0.15 – 0.30 mm`) dùng trực tiếp cho máy cắt CNC Router / Laser.

![Tổng thể 3D FreeCAD](docs/freecad_01_full_isometric.png)

---

## 1. Đặc Điểm Thiết Kế Cơ Khí Nổi Bật

1. **Ghép hoàn toàn từ 7 thanh nhôm định hình `2040` dài `1000 mm` (`1m`) nguyên cây**:
   - Không cần cắt vụn thanh nhôm nào: 4 thanh ghép thành 2 ray trục Y dài `2000 mm`, 2 thanh giằng ngang đầu-cuối `1000 mm`, 1 thanh làm dầm ngang cổng trục X `1000 mm`.
   - **Mối nối `1m + 1m` tại `Y = 1000 mm` không cấn bánh xe**: Tấm Pad nối thẳng (`120 x 38 mm`) và chân đỡ giữa chữ L bắt ở **mặt ngoài** thanh nhôm `2040`, để trống hoàn toàn rãnh V mặt đỉnh, mặt đáy và mặt trong cho 4 bánh xe POM V-Wheel lăn êm qua mối nối (`0.0000 mm³` va chạm hình học).
2. **Truyền động 3 động cơ `Step 42` (NEMA 17) — Chạy `Dual-Y` chống vặn cổng trục**:
   - 2 động cơ `Step 42` kéo song song hai bên trục Y (`Y1_Left`, `Y2_Right`) + 1 động cơ `Step 42` kéo đầu quét trục X qua dây đai `GT2` và puly `20T` (độ phân giải `80 bước/mm` ở vi bước `1/16`).
3. **5 Cảm biến quang chữ U `EX68xx` có Tự Căn Vuông Góc (`Dual-Y Auto-Squaring`)**:
   - Tách riêng 2 cảm biến gốc `EX68xx_Y1_Home` (Trái) và `EX68xx_Y2_Home` (Phải): mỗi lần về Home, Raspberry Pi dừng độc lập từng động cơ Y ngay khi lá chắn cắt tia hồng ngoại, tự động chỉnh dầm ngang `1000 mm` vuông góc `90.00°` với ray `2000 mm`.
   - Khe chữ U đặt dọc theo phương di chuyển nên lá chắn đi xuyên qua khe an toàn, không bao giờ đâm gãy cảm biến nếu chạy quá đà.
4. **Cụm Đầu Quét `Raspberry Pi + Camera 5MP + Vòng Đèn LED Ø66mm`**:
   - Camera 5MP (`OV5647`) soi vuông góc `90°` sát mặt gỗ -> **triệt tiêu hoàn toàn sai số phối cảnh độ dày tấm gỗ (Parallax)**.
   - Raspberry Pi đặt ngay trên xe trượt trục X, dùng cáp CSI ngắn `15 cm` nối thẳng xuống Camera 5MP giúp chống nhiễu tuyệt đối từ dây động cơ.

![Chi tiết cơ cấu 3D](docs/freecad_02_mechanism_details.png)
![Hình chiếu kỹ thuật 2D](docs/freecad_03_orthographic_blueprint.png)

---

## 2. Bộ 9 File `.STL` Tối Ưu Cho Máy In 3D (Hệ Nhôm `2040`)

Toàn bộ pát gá trong thư mục [`3d_print_stls_2040/`](3d_print_stls_2040/) được thiết kế chuyên biệt cho in 3D FDM (Bambu Studio / OrcaSlicer / Cura):
- **Có gân tam giác tăng cứng 3D** dày `8–9 mm`, chịu lực căng đai GT2 hành trình 2 mét.
- **Đặt sẵn mặt phẳng đáy tại `Z = 0` — In thẳng 100% KHÔNG CẦN SUPPORT**.
- **Đã bù dung sai lỗ in 3D (`+0.25 mm`)**: lỗ ốc M5 = `Ø5.30 mm`, lỗ trụ lệch tâm 5mm = `Ø7.35 mm`, lỗ M3 = `Ø3.30 mm`, tích hợp sẵn trụ bắt vít trực tiếp cho Raspberry Pi và Camera 5MP.

![Bộ 9 file STL in 3D](docs/freecad_05_3dprint_stls_showcase.png)

| File STL (`3d_print_stls_2040/`) | Số lượng in | Kích thước (mm) | Ghi chú vật liệu & lắp ráp |
| :--- | :---: | :---: | :--- |
| `01_Support_Foot_2040_Riser25mm_x6.stl` | **6 cái** | `52 x 64 x 65` | Kê ray Y `2040` cao cách mặt bàn `25 mm` |
| `02_Y_Gantry_Carriage_Left_x1.stl` | **1 cái** | `110 x 128 x 38` | Má trượt trục Y bên Trái + kệ đỡ thanh X `1m` |
| `03_Y_Gantry_Carriage_Right_x1.stl` | **1 cái** | `110 x 128 x 38` | Má trượt trục Y bên Phải (đối xứng gương) |
| `04A_X_Wheel_Carriage_Plate_x1.stl` | **1 cái** | `98 x 92 x 20.5` | Xe trượt 4 bánh V-Wheel trục X + kẹp đai GT2 |
| `04B_Pi_Cam5MP_And_RingLED_Bracket_x1.stl` | **1 cái** | `92 x 82 x 24` | Giá đỡ Raspberry Pi + Cam 5MP + Vòng LED Ø66 |
| `05_Step42_NEMA17_Motor_Mount_2040_x3.stl` | **3 cái** | `58 x 82 x 32` | Bát gá động cơ Step 42 (`Y1`, `Y2`, `X`) |
| `06_GT2_Idler_Tensioner_2040_x3.stl` | **3 cái** | `46 x 68 x 28` | Bát căng đai puly không răng GT2 |
| `07_EX68xx_USensor_Slotted_Mount_x5.stl` | **5 cái** | `38 x 34 x 30` | Pát gá cảm biến chữ U `EX68xx` có rãnh trượt |
| `08_EX68xx_Optical_Flag_PRINT_BLACK_x4.stl` | **4 cái** | `20 x 42 x 4.5` | **Bắt buộc in NHỰA MÀU ĐEN** để chắn kín tia hồng ngoại |

### Thông số Slicer khuyến nghị (Bambu Studio / OrcaSlicer)
- **Nhựa in**: `PETG`, `ABS/ASA` hoặc `PLA+` (riêng file số `08` in nhựa **Đen**).
- **Chiều cao lớp (Layer Height)**: `0.20 mm` (Nozzle `0.4 mm`).
- **Số lớp thành (Wall loops)**: `4 walls` (~`1.6 mm` vỏ đặc cực khỏe quanh lỗ ốc).
- **Độ đặc ruột (Infill)**: `35% – 40% Gyroid` hoặc `Grid`.
- **Support**: **`OFF` (Tắt hoàn toàn)**.

---

## 3. Cấu Trúc Thư Mục Dự Án

```text
CNC-PatternScanner-2000x1000/
├── freecad_3d_model/
│   ├── xy_pattern_scanner_2000x1000.FCStd    # File lắp ráp 3D gốc FreeCAD 1.1.1 (63 chi tiết)
│   ├── xy_pattern_scanner_2000x1000.step     # File 3D STEP chuẩn công nghiệp
│   ├── apply_colors.FCMacro                  # Macro tự động tô màu trong FreeCAD GUI
│   ├── build_xy_scanner.py                   # Script tham số dựng tổng thể máy
│   └── build_3dprint_stls.py                 # Script tham số xuất bộ STL in 3D có gân tăng cứng
├── 3d_print_stls_2040/                       # Trọn bộ 9 file .STL in 3D + file FCStd gộp
├── dxf_laser_plates_1to1/                    # Bộ bản vẽ 2D .DXF tỉ lệ 1:1 (nếu muốn cắt Laser tấm phẳng)
├── raspberry_pi_controller/
│   ├── pi_xy_pattern_scanner.py              # Phần mềm điều khiển Step42 + EX68xx + Cam 5MP xuất DXF
│   └── requirements.txt
└── docs/                                     # Hình ảnh render kỹ thuật & sơ đồ
```

---

## 4. Sơ Đồ Đấu Dây Điện & Chạy Phần Mềm Raspberry Pi

> **Cảnh báo an toàn GPIO 3.3V**: Cảm biến chữ U `EX68xx` dùng nguồn `12V–24V` (ngõ ra NPN). Hãy đấu ngõ ra qua **module cách ly quang `PC817`** về mức logic `3.3V` trước khi vào các chân GPIO `5, 6, 13, 19, 26` của Raspberry Pi.

### Chạy thử mô phỏng xuất DXF trên máy tính (Windows/Linux):
```bash
pip install -r raspberry_pi_controller/requirements.txt
python raspberry_pi_controller/pi_xy_pattern_scanner.py --simulate --output scanned_rap_go.dxf
```

### Chạy thực tế trên Raspberry Pi 4B / Pi 5:
```bash
sudo apt update && sudo apt install -y python3-picamera2 python3-opencv python3-rpi-lgpio
pip3 install ezdxf
python3 raspberry_pi_controller/pi_xy_pattern_scanner.py --output rap_go_01.dxf
```
