# CNC-PatternScanner-2000x1000

**Máy Số Hóa Dập Gỗ & Dập Nhựa 2D Thành Bản Vẽ `DWG / DXF` Tỉ Lệ 1:1 (`2000 x 1000 mm`) — Phiên Bản Hệ Khung Full Nhôm Định Hình `2020`**  
*(Hệ Khung `7` Thanh Nhôm `2020` `1m` Không Cắt | `15` Part In 3D Khối Đặc Đáy Phẳng `Z = 0` | `0.00 mm³` Va Chạm Tĩnh, Động & Dây Điện | Trạm Driver Hộp Kín: Nguồn Tổ Ong `12V` + Hạ Áp `LM2576 5V` + Đệm Xung `ULN2803A` + `3x` Đế `A4988` | Trạm Đầu Quét Pi: Dây `12V` Qua Máng Xích -> `Mini 5V` + `Relay` Bật/Tắt Vòng `LED Ø66` + `Cam 5MP` + Gá Tinh Chỉnh Vuông Góc `2` Trục `Roll & Pitch ±5°` + Thước Thủy Tròn `Ø15 mm`)*

Hệ thống quét quang học biên dạng phôi **dập gỗ 2D** và **dập nhựa 2D** khổ lớn ngoài thực tế thành file bản vẽ kỹ thuật **`DWG / DXF` chuẩn AutoCAD tỉ lệ 1:1** (sai số `±0.15 – 0.25 mm`).

![Tổng thể 3D FreeCAD](docs/freecad_01_full_isometric.png)

---

## 1. Điểm Nổi Bật Của Thiết Kế Cơ Khí & Điện (Phiên Bản Full Nhôm `2020` Không Va Chạm)

1. **Hệ Khung Full Nhôm Định Hình `2020` (`20 × 20 mm` — `7` Thanh `1000 mm` Không Cần Cắt) & `15` File `.STL` In 3D Chống Xoay Tuyệt Đối**:
   - Toàn bộ khung máy và dầm ngang cổng trục X sử dụng **`100%` nhôm định hình `2020` (`20 × 20 mm`)**: `4` thanh `1m` nối thành `2` ray trục Y dài `2000 mm` (nâng cao `30 mm` khỏi mặt bàn bằng `8` chân đế khối đặc đặt sát hai bên mối nối `Y = 885 & 1115 mm` chống võng tuyệt đối), `2` thanh ngang trước/sau `1m`, và `1` thanh dầm cổng trục X `1m` (`Z = 117..137 mm`).
   - **Tất cả `15` part in 3D (`44` chi tiết)** đều ôm trọn đủ **`20.0 mm`** bề mặt thanh nhôm `2020` và **triệt tiêu hoàn toàn hiện tượng xoay quanh rãnh đơn `2020`** bằng 1 trong 2 kết cấu:
     * **Kẹp vuông góc `2` mặt thanh nhôm `2020`**: Gá động cơ `Step 42` (`05`, `4` ốc `M5`), Gá con lăn tì đai `GT2` (`06`, `4` ốc `M5`), và Má trượt cổng trục Y (`02` & `03`, kẹp đáy + lưng dầm X `2020`).
     * **Bắt `2` bu lông `M5` trải rộng dọc theo rãnh `T-slot` `2020`**: Chân đế khối đặc (`01`, bước ốc `48 mm`), Part gá xích điện Y (`03B`), Gá công tắc `[KW11-3Z-2]` (`07`), Tay đỡ máng xích (`08`), Kẹp máng dây điện ngoài biên (`09`), và Hộp điện kín (`10A`, `4` ốc `M5`).
   - **Thu gọn khoảng cách tâm bánh xe `V-Wheel` xuống chuẩn `39.0 mm` cho toàn bộ nhôm `2020`**: Cả Má trượt cổng trục Y (`02/03`) và Xe trượt đầu quét X (`04A`, cao `77 mm`, mặt đỉnh phẳng `100%` in lật úp không support) đều dùng bước trục con lăn `39.0 mm` + bạc lệch tâm OpenBuilds ôm khít rãnh V-slot `2020`.
   - **Má trượt Y đối xứng (`02` & `03`) + Tách rời Part gá xích điện Y (`03B_Y_Drag_Chain_Moving_Bracket_2020_x1.stl`)**: Mặt đỉnh chạy liền phẳng `Z = 96.85 mm` (`0` rãnh bậc thừa), khối neo dây rút vách đặc dày `> 4.3 – 21 mm` ép trực tiếp hai mặt răng `GT2`, và gá xích điện Y tách thành part rời `03B` bắt chung cả `2` bu lông `M5` sau dầm X.
   - **Cơ cấu tinh chỉnh góc vuông góc `2` trục (`Roll & Pitch ±5°`) cho Hộp Pi/Camera (`04D`) + Thước thủy bọt nước tròn `Ø15 mm`**: Cho phép vặn `2` vít tinh chỉnh `M3` cân bằng nghiêng Trái/Phải (`Roll`) và `1` vít tinh chỉnh `M3` chỉnh gật gù Trước/Sau (`Pitch`) kết hợp rãnh cung tròn khóa cứng bằng `7` bu lông `M4`, đảm bảo trục quang học Camera `5MP` luôn vuông góc tuyệt đối `90.00°` với mặt bàn ngay cả khi dầm `2020` có độ võng vi mô.
2. **Đã Kiểm Chứng `0.000 mm³` Va Chạm Tĩnh, `0.000 mm³` Dây Điện Xuyên Khối & `0` Va Chạm Quét Động Toàn Hành Trình (`X = 170.3..829.7 mm`, `Y = 145.8..1854.2 mm`)**:
   - **Đảo chiều bu lông trục con lăn V-Wheel chuẩn OpenBuilds**: Đưa mũ vít `M5` siêu mỏng (`Ultra-Low-Profile 1.5 mm`) ra phía ngoài thanh nhôm `2020` và đưa tán khóa `M5 Nyloc` vào mặt trong xe trượt, tạo khe hở an toàn `>= 2.92 mm` suốt hành trình.
   - **Mỗi góc khung `2020` (`4 góc`) khóa bằng `7` bu lông `M5`** (Ke đúc góc `2020` + Tấm chữ L mặt đáy `4` ốc + Bu lông `M5x28` xuyên tâm), mối nối `1m + 1m` khóa bằng **Pad `2020` `4` ốc `M5`**, và dầm ngang X `2020` khóa bằng **`6` ốc `M5` (`3 ốc/bên`)** trên hai mặt vuông góc.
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
   - Cả hai file [xy_pattern_scanner_2000x1000.FCStd](freecad_3d_model/xy_pattern_scanner_2000x1000.FCStd) và [all_3d_printed_parts_2020.FCStd](3d_print_stls_2020/all_3d_printed_parts_2020.FCStd) đều đã được lưu kèm `GuiDocument.xml` (mở trực tiếp trong FreeCAD 1.1 hiển thị đầy đủ màu sắc từng bo mạch, nguồn tổ ong, nắp che trong suốt và cây thư mục tiếng Việt rõ ràng).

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

## 3. Bộ 15 File `.STL` In 3D Hệ Full Nhôm `2020` (Tổng 44 Chi Tiết In — Mặt Đáy Phẳng 100%, Không Cần Support)

![Bộ 15 file STL khối đặc in 3D hệ nhôm 2020](docs/freecad_05_3dprint_stls_showcase.png)

| STT | File STL (`3d_print_stls_2020/`) | SL | Công dụng & Đặc điểm kết cấu (Chuẩn Full Nhôm `2020`) |
| :-: | :--- | :-: | :--- |
| 1 | `01_Support_Foot_2020_SolidBlock_x8.stl` | **8** | Chân đế **khối đặc** `36x80x50 mm` nâng ray `2020` cao `30 mm`, `2` lỗ `M5` bước `48 mm` chống xoay + `2` lỗ bàn |
| 2 | `02_Y_Gantry_Carriage_2020_Left_x1.stl` | **1** | Má trượt Y Trái hệ `2020` (**tâm V-Wheel `39 mm` + đỉnh phẳng không rãnh bậc + khối neo dây rút dày**) |
| 3 | `03_Y_Gantry_Carriage_2020_Right_x1.stl` | **1** | Má trượt Y Phải hệ `2020` (**đối xứng 100% với má Trái**, lưng phẳng `X = 32.2 mm` in không support) |
| 4 | `03B_Y_Drag_Chain_Moving_Bracket_2020_x1.stl` | **1** | **Part rời gá đầu động máng xích trục Y** (bắt ngang cả `2` ốc `M5` sau dầm X `2020` chống xoay, đáy phẳng `Z=0`) |
| 5 | `04A_X_Wheel_Carriage_2020_Plate_x1.stl` | **1** | Xe trượt X hệ `2020` (**tâm V-Wheel `39 mm` ôm khít dầm `2020`, đỉnh phẳng `Z=172 mm` in lật úp `0` support**) |
| 6 | `04D_ScanHead_2Axis_Tilt_Adjuster_x1.stl` | **1** | **Gá trung gian tinh chỉnh góc vuông góc `2` trục (`Roll & Pitch ±5°`)** + trụ tì vít `Pitch` cho Hộp Pi/Camera |
| 7 | `04B_Pi_Cam5MP_Enclosure_Pad_x1.stl` | **1** | **Hộp gá Pi 4B + Cam 5MP (4 trụ M2) + Mini 5V + Relay** (rãnh cung tròn & tai vít `M3` chỉnh `Pitch`) |
| 8 | `04C_Pi_Cam_Cover_With_4010_Fan_Mount_x1.stl` | **1** | **Nắp Cover Quạt `4010` + Hốc gắn thước thủy bọt nước tròn `Ø15 mm`** căn vuông góc `90°` |
| 9 | `05_Step42_Motor_Mount_2020_SolidBlock_x3.stl` | **3** | Gá động cơ `Step 42` **khối đặc `68x80x34 mm` ôm vuông góc `2` mặt nhôm `2020`** (`4 ốc M5` + `4 ốc M3`) |
| 10 | `06_GT2_Idler_Roller_2020_SolidBlock_x3.stl` | **3** | Gá con lăn tì GT2 **khối đặc `52x64x56 mm` ôm vuông góc `2` mặt nhôm `2020`** (`4 ốc M5` chống xoay tuyệt đối) |
| 11 | `07_KW11_3Z2_Inline_Switch_Mount_2020_x5.stl` | **5** | Gá công tắc `[KW11-3Z-2]` đặt trực diện **ôm đủ `20 mm` nhôm `2020`** (`2` ốc `M5` ngang chống xoay + giếng luồn dây) |
| 12 | `08_Drag_Chain_Trough_Support_2020_x6.stl` | **6** | Tay đỡ máng xích **khối đặc `36x32x39 mm` ôm đủ `20 mm` nhôm `2020`** (`2` ốc `M5` ngang chống xoay) |
| 13 | `09_2020_Wire_Duct_Clip_x10.stl` | **10** | Kẹp máng dẫn điện **ôm đủ `20 mm` nhôm `2020`** (`2` ốc `M5` ngang), đưa máng dây ra ngoài biên chân đế (`0` xuyên khối) |
| 14 | `10A_Enclosed_Driver_And_12V_PSU_Box_2020_x1.stl` | **1** | **Hộp điện kín vách cao `56 mm` bắt `4` ốc `M5` vào ray `2020`, bảo vệ kín Nguồn tổ ong `12V` & `3` đế `A4988`** |
| 15 | `10B_Full_Driver_And_12V_PSU_Vent_Lid_x1.stl` | **1** | **Nắp che kín toàn bộ Hộp Driver & Nguồn tổ ong** (`128x228x4 mm`, `6` ốc `M3`, `2` vùng khe gió) |

---

## 4. Phần Mềm Desktop GUI Độc Lập `LAK Pattern Scanner Studio` (`lak_app/`)

Ứng dụng cửa sổ **Desktop GUI độc lập** mang tiền tố **`LAK`** ([run_lak_desktop.py](run_lak_desktop.py) / nhấp đúp [LAK_Start_App.bat](LAK_Start_App.bat) — chạy cửa sổ phần mềm riêng biệt trực tiếp trên Windows và Raspberry Pi OS, không cần trình duyệt hay web server; ngoài ra vẫn kèm bản điều khiển từ xa qua mạng LAN [run_lak_app.py](run_lak_app.py) khi cần):

1. **Full Chức Năng Điều Khiển Cổng Trục (`LAKGantryController` — [lak_gantry.py](lak_app/lak_gantry.py))**:
   - Hiển thị song song 2 hệ tọa độ **DRO (`MPos` gốc máy & `WPos / G54` gốc rập)**, đặt gốc nhanh `X=0`, `Y=0`, `Đặt Gốc Rập (XY=0)`, `Về Gốc Rập (W0,0)`.
   - **`Home All (Dual-Y Auto-Square)`**: Tự động căn vuông góc độc lập 2 trục `Y1_Left` & `Y2_Right` trên công tắc `[KW11-3Z-2]` rồi về gốc `X`.
   - **Jog 8 hướng** (kèm điều khiển bằng phím mũi tên bàn phím), chọn bước Jog (`0.1 .. 250 mm`), chỉnh tốc độ Jog, **Feedrate Override (`25% .. 200%`)**, `Feed Hold (Tạm dừng)`, `Resume (Tiếp tục)`, khóa/nhả động cơ `Step 42`, bật/tắt `Relay Đèn Vòng LED Ø66`, đi tới tọa độ bất kỳ, bảng lệnh **MDI G-Code** (`G0/G1`, `G28`, `G90/G91`, `G92`, `M3/M5`, `M17/M18`, `?`), giám sát trực tiếp `5` đèn trạng thái `[KW11-3Z-2]` và nút **`E-STOP`** khẩn cấp.
2. **Setup Nhập Khổ Rập & Dự Đoán Trước Kích Thước Khung Bao (`LAKPatternEnvelopeSetup` — [lak_config.py](lak_app/lak_config.py))**:
   - Nhập mã rập (`LAK-...`), loại vật liệu & độ dày phôi, gốc đặt rập `(X0, Y0)` (hoặc bấm `Lấy Pos` lấy ngay vị trí đầu quét hiện tại), **chiều rộng `W` × chiều dài `H` dự kiến của rập** và **lề an toàn (`Margin`)**.
   - Tự động vẽ trực quan **Khổ rập dự kiến** + **Khung bao quét an toàn** lên mặt bàn `2000 × 1000 mm`, cảnh báo đỏ tức thì nếu vượt hành trình máy, tính trước số khung ảnh Camera `FOV 112.6 × 84.5 mm`, thời gian quét dự kiến và có nút **`Chạy Dạo Khung Bao (Dry-Run)`** để đầu quét bật LED chạy dạo 4 góc kiểm tra phôi thực tế trước khi quét.
3. **Hiển Thị Biên Dạng Realtime Khi Quét → Duyệt `Check OKEI` → Xuất `DWG` Hoặc `DXF` 1:1 ([lak_scanner.py](lak_app/lak_scanner.py), [lak_cad_exporter.py](lak_app/lak_cad_exporter.py))**:
   - Truyền trực tiếp từng điểm biên ngoài và các lỗ khoét bên trong qua WebSocket `25 Hz` ngay khi đầu quét di chuyển, kèm khung hình mô phỏng/trực tiếp **Camera 5MP đồng trục**.
   - Sau khi quét xong `100%`, hệ thống **khóa nút xuất CAD** ở trạng thái **`CHỜ CHECK OKEI`** để người vận hành đối chiếu `Kích thước bao thực đo vs Khổ rập nhập`, đo kiểm bằng **Thước đo 2 điểm**, chỉnh độ mịn làm trơn `RDP ε`, bật/tắt lỗ khoét, rồi bấm **`✓ XÁC NHẬN BIÊN DẠNG OKEI`** mới mở khóa hai nút **`Xuất File DXF (1:1)`** và **`Xuất File DWG (1:1)`** (lưu vào `lak_exports/` với hệ layer chuẩn `LAK_OUTER_CONTOUR`, `LAK_INNER_HOLES`, `LAK_BOUNDING_BOX`, `LAK_TITLE_INFO`).

```bash
# Khởi chạy ứng dụng cửa sổ Desktop GUI gốc LAK Pattern Scanner Studio (hoặc nhấp đúp LAK_Start_App.bat):
python run_lak_desktop.py
```

---

## 5. Chạy Script CLI Quét Độc Lập Trên Raspberry Pi

```bash
pip install -r raspberry_pi_controller/requirements.txt
python raspberry_pi_controller/pi_xy_pattern_scanner.py --simulate --output sample_dwg_dxf_outputs/scanned_wood_and_plastic_2d_1to1.dwg
```
