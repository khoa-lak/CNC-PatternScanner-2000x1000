# CNC-PatternScanner-2000x1000

**Máy Số Hóa Dập Gỗ & Dập Nhựa 2D Thành Bản Vẽ `DWG / DXF` Tỉ Lệ 1:1 (`2000 x 1000 mm`)**  
*(Part In 3D Khối Đặc Nguyên Khối | `0.00 mm³` Va Chạm | Trạm Driver: Nguồn Tổ Ong `12V` + Hạ Áp `LM2576 5V` + Đệm Xung `ULN2803` + `3x` Đế Gắn `A4988` | Trạm Đầu Quét Pi: Dây `12V` Qua Máng Xích -> Mạch `Mini 5V` + `Relay` Bật/Tắt Vòng `LED Ø66` + `Cam 5MP` + Quạt `4010`)*

Hệ thống quét quang học biên dạng phôi **dập gỗ 2D** và **dập nhựa 2D** khổ lớn ngoài thực tế thành file bản vẽ kỹ thuật **`DWG / DXF` chuẩn AutoCAD tỉ lệ 1:1** (sai số `±0.15 – 0.25 mm`).

![Tổng thể 3D FreeCAD](docs/freecad_01_full_isometric.png)

---

## 1. Điểm Nổi Bật Của Thiết Kế Cơ Khí & Điện (Phiên Bản Khối Đặc Không Va Chạm)

1. **Thiết kế 14 Chi Tiết In 3D Khối Đặc — Mặt Đáy Phẳng `100%` (`Z = 0`), Topology Sạch (`isValid = True`), Không Khoét Đục Dư Thừa**:
   - **8 Chân đế khối đặc (`36 x 80 x 65 mm`)**: Khối đặc nguyên khối có khoan bậc âm mũ (`Counterbore Ø10.4 mm`) cho `4` bu lông `M5` bắt vào rãnh nhôm `2040` theo bước chuẩn `48 mm` (dư vách đầu `10.8 mm`) và `2` bu lông `M5` neo xuống bàn đặt tách biệt ở giữa (`Y = 30 & 50 mm`, không giao cắt bậc âm mũ bên trong).
   - **3 Gá động cơ `Step 42` khối đặc (`68 x 80 x 54 mm`)** & **3 Gá con lăn tì đai `GT2` khối đặc (`52 x 64 x 58 mm`)**: Khối chữ C nguyên khối không khoét hông, đặt cách góc khung `16 mm` tránh hoàn toàn mũ ốc xuyên tâm góc; in phẳng trực tiếp trên mặt lưng chữ C mà không cần support.
   - **Má trượt Y (`02/03`), Xe trượt X (`04A`), Hộp Pi/Cam (`04B`) và Cover Quạt `4010` (`04C`)**: Toàn bộ được thiết kế mặt phẳng chuẩn đồng phẳng `100%` trên bàn in `Z = 0` (lưng phẳng `X = 32.2 mm` cho má Y, lật đỉnh phẳng `Z = 168 mm` cho xe X, đáy phẳng `Z = 114 mm` cho hộp Pi/Cam, và mái phẳng `Z = 179.5 mm` âm quạt `4010` cho Cover).
2. **Đã Kiểm Chứng `0.000 mm³` Va Chạm Tĩnh & Quét Động Toàn Hành Trình (`X = 150..850 mm`, `Y = 122..1878 mm`)**:
   - **Đảo chiều bu lông trục con lăn V-Wheel chuẩn OpenBuilds**: Đưa mũ vít `M5` siêu mỏng (`Ultra-Low-Profile 1.5 mm`) ra phía ngoài thanh nhôm và đưa tán khóa `M5 Nyloc` vào mặt trong xe trượt, tạo khe hở không khí an toàn `>= 2.92 mm` khi cổng trục lướt qua toàn bộ `8` chân đế, tấm nối `LinkPad` và hộp điện.
   - **Mỗi góc khung chính (`4 góc`) khóa bằng `10` bu lông `M5`**, mối nối `1m + 1m` khóa bằng **Pad `8` ốc `M5`**, và dầm ngang X khóa bằng **`10` ốc `M5` (`5 ốc/bên`)** trên hai mặt vuông góc.
3. **5 Công Tắc Hành Trình `[KW11-3Z-2]` Bố Trí Trực Diện Thẳng Hàng Mũi Xe Trượt (`Head-On Inline Actuation`)**:
   - Toàn bộ `5` công tắc `[KW11-3Z-2]` được gá đứng ngay trên đúng làn chạy của bản xe trượt (`X = 26.4 .. 32.8 mm` trên trục Y và `Y = gy - 22.8 .. -16.4 mm` trên trục X), với **con lăn đỏ `Ø4.9 mm` hướng thẳng ngược chiều đón đầu mũi xe trượt**.
   - Trên thân `Y_Gantry_Carriage` (`02/03`) và `X_Wheel_Carriage` (`04A`) đúc liền **mũi chạm nguyên khối** lao thẳng chính diện vào con lăn đỏ của `[KW11-3Z-2]` (loại bỏ hoàn toàn vấu bắt ốc rời), đồng thời vách gá công tắc nằm lệch sang một bên ngoài biên xe và chừa khoảng hở an toàn `>= 6.6 mm` trước thân công tắc.
4. **Rãnh Luồn Đai Mở `GT2` Khóa Bằng Dây Rút Nhựa Trực Tiếp Trên Các Part Trượt (Không Cần Part Kẹp Đai)**:
   - Hai vai trước/sau của Má trượt Y (`02/03`) và hai vai trái/phải của Xe trượt X (`04A`) đúc sẵn **rãnh chữ U có gờ răng chống trượt + trụ neo vòng đai gập `180°` + `2` khe xỏ dây rút nhựa (`4.4 × 2.6 mm`) cho mỗi đầu đai**.
   - Khi lắp máy chỉ cần luồn đầu đai `GT2` vòng qua trụ neo gập ngược `180°` (hai mặt răng `2.0 mm` tự khóa khít vào nhau) rồi xỏ **`2` sợi dây rút nhựa (`12` dây rút toàn máy)** rút siết chặt — cực kỳ chắc chắn, căng đai nhanh và không cần in thêm bất kỳ mảnh kẹp rời hay ốc `M3` kẹp đai nào.
5. **Kiến Trúc Phân Bổ Nguồn & Điều Khiển 2 Trạm Chuyên Nghiệp (Chống Nhiễu Xung & Không Sụt Áp Cáp Dài)**:
   - **Tại Trạm Driver cố định góc sau bên trái (`10A` + `10B`)**:
     * **Nguồn tổ ong `12V 10A`** (vỏ nhôm đột lỗ tổ ong đặt trên khay thoáng khí phía sau + công tắc nguồn AC tổng) cấp nguồn `12V` động lực trực tiếp cho `3` đế Driver và đưa `12V` đi nuôi đầu quét Pi.
     * **Mạch giảm áp `LM2576` (`12V -> 5V`)**: Hạ áp độc lập xuống `5V` cấp nguồn logic (`VDD`) cho mạch đệm `ULN2803` và `3` mạch đế `A4988`.
     * **Mạch chuyển mức / đệm xung `ULN2803` (+ mạng trở kéo `5V`)**: Nhận tín hiệu `DIR, PUL (STEP), EN` mức `3.3V` từ Raspberry Pi đi qua máng xích về, đệm dòng và chuyển mức lên xung `5V` vuông sắc nét chống nhiễu tuyệt đối trước khi chia sang `3` mạch đế `A4988`.
     * **`3x` Mạch đế ra chân gắn Driver `A4988` + `3x Driver A4988` + Tản nhiệt nhôm**: Mỗi đế có sẵn cầu gạt `DIP 3` công tắc chọn vi bước (`1/16`), tụ lọc nguồn `100µF`, domino nguồn `12V` và giắc `XH2.54 4-pin` xuất ra `3` động cơ `Step 42` (`Y1_Left`, `Y2_Right`, `X_Axis`).
   - **Tại Trạm Đầu Quét Pi di động trên xe trượt X (`04B` + `04C`)**:
     * **Đường dây nguồn `12V` (Đỏ / Đen)** lấy trực tiếp từ cầu đấu `+V / -V` của **Nguồn tổ ong `12V`**, đi gọn vào **máng dẫn điện cố định bên hông -> máng xích trục Y (`2m`) -> máng xích trục X (`1m`) -> đi vào hộp Pi** (truyền tải ở mức `12V` giúp dòng điện nhỏ hơn `2.4 lần` và không bao giờ bị sụt áp `5V` của Raspberry Pi trên quãng cáp `~3.2 m`).
     * **Mạch hạ áp `Mini 5V` (`MP1584EN / Mini-360`)**: Đặt ngay trong khoang phụ phía trước hộp `04B`, hạ từ `12V` xuống `5.1V` tại chỗ để cấp nguồn ổn định cho **Raspberry Pi**, **Camera `5MP` (`OV5647`)**, **Quạt tản nhiệt `4010`** và **Mạch Relay**.
     * **Mạch `Relay 5V` 1 kênh bật/tắt đèn LED**: Nhận lệnh từ chân `GPIO18` của Raspberry Pi để đóng/ngắt tiếp điểm `COM -> NO` bật sáng **Vòng đèn `LED` đồng trục `Ø66 mm`** khi bắt đầu quét phôi và tự động tắt đèn khi quét xong.
6. **Nhúng Sẵn Phối Màu `GuiDocument.xml` Trong FreeCAD 1.1**:
   - Cả hai file [xy_pattern_scanner_2000x1000.FCStd](freecad_3d_model/xy_pattern_scanner_2000x1000.FCStd) và [all_3d_printed_parts_2040.FCStd](3d_print_stls_2040/all_3d_printed_parts_2040.FCStd) đều đã được lưu kèm `GuiDocument.xml` (mở trực tiếp trong FreeCAD 1.1 hiển thị đầy đủ màu sắc từng bo mạch, nguồn tổ ong, nắp che trong suốt và cây thư mục tiếng Việt rõ ràng).

![Chi tiết kẹp răng căng đai GT2 trên xe trượt & hệ dây điện B-Spline mềm mại](docs/freecad_07_gt2_belt_clamps_and_smooth_wiring.png)
![Chi tiết cụm Hộp Pi + Cam 5MP + Cover + Quạt 4010 + Vòng LED Ø66](docs/freecad_06_pi_cam_fan_cover_detail.png)
![Chi tiết khối đặc, ốc vít, bạc đạn 625ZZ/F625ZZ & vấu cứng KW11-3Z-2](docs/freecad_02_mechanism_details.png)
![Hộp điện góc máy, Jack DC cố định & máng xích toàn hành trình](docs/freecad_04_electronics_wiring_dcjack.png)
![Hình chiếu kỹ thuật 2D toàn hành trình](docs/freecad_03_orthographic_blueprint.png)

---

## 2. Tiêu Chuẩn Quang Học Khoảng Cách Camera (`WD`) & Chiếu Sáng Vòng LED Đồng Trục

1. **Khoảng cách chuẩn từ Camera 5MP (`OV5647`) tới mặt bàn / phôi (`Z_lens = 122 mm ± 4 mm`)**:
   - Với ống kính chuẩn `OV5647` (`tiêu cự f = 3.6 mm`, góc mở ngang `FOV = 53.5°`), khoảng cách làm việc tối ưu từ thấu kính tới mặt trên phôi (`Working Distance - WD`) là **`110 – 125 mm`** (tương ứng cao độ thấu kính `Z_lens = 122 mm` so với mặt bàn `Z = 0` cho phôi dày `5 – 12 mm`):
     - **Trường nhìn (`FOV`)**: Đạt `~113 x 85 mm`, cho độ phân giải không gian **`~0.044 mm/pixel`** ở `2592 x 1944 px` (đủ mịn để nội suy dưới điểm ảnh đạt độ chính xác bản vẽ `DWG` `±0.10 – 0.20 mm`).
     - **Triệt tiêu sai số thị sai độ dày phôi (`Parallax`)**: Trục quang học được khóa vuông góc `90.00°` với mặt bàn nhờ **cặp gờ dẫn hướng âm dương thẳng đứng** giữa `X_Wheel_Carriage_In3D` (`04A`) và `Pad_Ga_Pi_Va_Cam_In3D` (`04B`), kèm **4 bu lông `M4` rãnh đứng (`±4 mm`)** vặn trực tiếp từ mặt trước để tinh chỉnh theo độ dày phôi.
     - **Lưu ý lấy nét ống kính `OV5647`**: Ống kính `OV5647` xuất xưởng thường khóa keo ở tiêu cự vô cực (`> 1 m`); khi lắp lên máy ở `WD ≈ 115 mm`, cần nhả giọt keo viền và xoay nhẹ vành ren thấu kính ngược chiều kim đồng hồ `~0.5 – 0.75 vòng` để lấy nét Macro sắc cạnh tại mặt phôi.
2. **Tại sao bắt buộc gắn Vòng Đèn LED Đồng Trục (`Ø66 mm`) + Tấm Tản Sáng ngay dưới Camera**:
   - **Xóa 100% bóng đổ giả từ đèn trần nhà xưởng**: Nếu dùng ánh sáng phòng chiếu xiên, cổng trục di chuyển sẽ đổ bóng đen sát mép phôi gỗ/nhựa khiến thuật toán bắt nhầm bóng đổ thành cạnh phôi (lệch `1 – 4 mm`). Vòng LED tròn `Ø66 mm` bao đồng tâm `360°` quanh ống kính chiếu thẳng xuống giúp mọi hướng mép cắt đều sáng đồng nhất, không có bóng đổ.
   - **Chống lóa cho phôi Dập Nhựa 2D & chắn nhiễu vào thấu kính**: Đáy hộp `04B` tích hợp **Vành chắn sáng ngoại lai (`Light Shroud`)**, **Ống ngăn sáng trung tâm (`Optical Baffle`)** tách biệt hoàn toàn khoang LED với thấu kính, và **Tấm tản sáng mờ (`Diffuser`)** tán đều ánh sáng để bề mặt nhựa PVC/Mica không bị chói đốm sáng.

---

## 3. Bộ 13 File `.STL` In 3D Khối Đặc (Tổng 42 Chi Tiết In — Mặt Đáy Phẳng 100%, Không Cần Support)

![Bộ 13 file STL khối đặc in 3D](docs/freecad_05_3dprint_stls_showcase.png)

| STT | File STL (`3d_print_stls_2040/`) | SL | Công dụng & Đặc điểm kết cấu |
| :-: | :--- | :-: | :--- |
| 1 | `01_Support_Foot_2040_SolidBlock_x8.stl` | **8** | Chân đế **khối đặc** `36x80x65 mm` nâng ray Y `25 mm`, 4 lỗ M5 bước `48 mm` + 2 lỗ bàn tách biệt |
| 2 | `02_Y_Gantry_Carriage_Left_x1.stl` | **1** | Má trượt Y Trái (**rãnh đai GT2 rút dây rút + mũi đúc liền chạm trực diện KW11**, lưng phẳng `100%`) |
| 3 | `03_Y_Gantry_Carriage_Right_x1.stl` | **1** | Má trượt Y Phải (đối xứng **rãnh đai GT2 rút dây rút + mũi chạm trực diện KW11**, lưng phẳng `100%`) |
| 4 | `04A_X_Wheel_Carriage_Plate_x1.stl` | **1** | Xe trượt 4 con lăn trục X (**4 khe xỏ dây rút khóa đai GT2 + 2 mũi chạm trực diện KW11**, lật phẳng `Z=0`) |
| 5 | `04B_Pi_Cam5MP_Enclosure_Pad_x1.stl` | **1** | **Pad hộp đáy phẳng `Z=114` gá Pi + Cam 5MP + Mạch Mini 5V + Mạch Relay bật/tắt LED** + Vành LED `Ø66` |
| 6 | `04C_Pi_Cam_Cover_With_4010_Fan_Mount_x1.stl` | **1** | **Nắp Cover mái phẳng `108x102x13.5 mm`** âm **Quạt `4010`** + khe thoáng nhiệt khoang Mini 5V & Relay |
| 7 | `05_Step42_Motor_Mount_SolidBlock_x3.stl` | **3** | Gá động cơ `Step 42` **khối đặc** (`5 ốc M5` âm mũ + `4 ốc M3` âm mũ) |
| 8 | `06_GT2_Idler_Roller_SolidBlock_x3.stl` | **3** | Gá con lăn tì GT2 **khối đặc `52x64x58 mm`** (không khoét hông, in phẳng lưng chữ C 0 support) |
| 9 | `07_KW11_3Z2_Inline_Switch_Mount_SolidBlock_x5.stl` | **5** | **Khối gá công tắc `[KW11-3Z-2]` đặt trực diện thẳng hàng mũi xe trượt** (đáy phẳng `Z=0`, 0 support) |
| 10 | `08_Drag_Chain_Trough_Support_Block_x6.stl` | **6** | Tay đỡ khối đặc cho máng xích toàn hành trình `2m` (trục Y) & `1m` (trục X) |
| 11 | `09_2040_Wire_Duct_Clip_x10.stl` | **10** | Kẹp giữ máng dẫn điện cố định dọc sườn khung nhôm `2040` |
| 12 | `10A_Driver_Box_And_12V_PSU_Tray_x1.stl` | **1** | **Hộp Driver (`LM2576 + ULN2803 + 3 đế A4988`) liền khay thoáng khí đỡ Nguồn tổ ong `12V`** (`124x224x65 mm`) |
| 13 | `10B_Driver_Compartment_Vent_Lid_x1.stl` | **1** | **Nắp che khoang mạch Driver** (`104x114x4 mm`, có khe thoáng nhiệt, mở nhanh `4` ốc `M3`) |

---

## 3. Chạy Phần Mềm Quét Dập Gỗ & Dập Nhựa 2D Xuất `DWG / DXF`

```bash
pip install -r raspberry_pi_controller/requirements.txt
python raspberry_pi_controller/pi_xy_pattern_scanner.py --simulate --output sample_dwg_dxf_outputs/scanned_wood_and_plastic_2d_1to1.dwg
```
