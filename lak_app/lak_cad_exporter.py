# -*- coding: utf-8 -*-
"""
LAK 1:1 AutoCAD DWG & DXF Exporter
Enforces operator post-scan review ('Check OKEI') before exporting 1:1 millimeter CAD drawings
with full `LAK_` layer hierarchy, inner cutouts/holes, bounding-box dimensions, and metadata block.
"""

import os
import glob
import time
import shutil
import subprocess
from typing import Dict, Any, List, Optional, Tuple

import ezdxf

from .lak_config import LAKMachineConfig, LAKPatternEnvelopeSetup, LAK_EXPORT_DIR

try:
    from ezdxf.addons import odafc
    HAS_EZDXF_ODAFC = True
except ImportError:
    HAS_EZDXF_ODAFC = False


class LAKCadExporter:
    def __init__(self, cfg: LAKMachineConfig):
        self.cfg = cfg

    def detect_dwg_backends(self) -> Dict[str, Any]:
        """Auto-detect available native binary DWG converters (`dxf2dwg` / `ODAFileConverter`)."""
        custom = (self.cfg.dwg_converter_path or "").strip().strip('"')
        custom_ok = bool(custom and os.path.exists(custom))

        dxf2dwg_bin = shutil.which("dxf2dwg") or shutil.which("dxf2dwg.exe")
        oda_bin = shutil.which("ODAFileConverter") or shutil.which("ODAFileConverter.exe")

        if not oda_bin and os.name == "nt":
            candidates = glob.glob(r"C:\Program Files\ODA\ODAFileConverter*\ODAFileConverter.exe") + \
                         glob.glob(r"C:\Program Files (x86)\ODA\ODAFileConverter*\ODAFileConverter.exe")
            if candidates:
                oda_bin = sorted(candidates)[-1]

        odafc_ready = False
        if HAS_EZDXF_ODAFC:
            if oda_bin:
                odafc.win_exec_path = oda_bin
                odafc.unix_exec_path = oda_bin
            try:
                odafc_ready = bool(odafc.is_installed())
            except Exception:
                odafc_ready = False

        active_backend = None
        if custom_ok:
            active_backend = f"Custom ({os.path.basename(custom)})"
        elif dxf2dwg_bin:
            active_backend = f"LibreDWG ({dxf2dwg_bin})"
        elif odafc_ready or oda_bin:
            active_backend = f"ODA File Converter ({oda_bin or 'odafc'})"

        return {
            "dxf_r2010_ready": True,
            "dwg_binary_ready": active_backend is not None,
            "active_dwg_backend": active_backend,
            "dxf2dwg_path": dxf2dwg_bin,
            "oda_path": oda_bin,
            "custom_path": custom if custom_ok else "",
            "install_hint_pi": "sudo apt update && sudo apt install -y libredwg-tools",
            "install_hint_win": "Cài ODA File Converter (miễn phí) hoặc dán đường dẫn dxf2dwg.exe / ODAFileConverter.exe trong Cài đặt LAK.",
        }

    def export_cad(
        self,
        fmt: str,
        cad_geom: Dict[str, Any],
        setup: LAKPatternEnvelopeSetup,
        normalize_origin: bool = True,
        include_bbox_dim: bool = True,
        custom_filename: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        Exports approved contour geometry to `.dxf` or `.dwg` at exact 1:1 millimeter scale (`$INSUNITS = 4`).
        """
        fmt_l = fmt.lower().strip().lstrip(".")
        if fmt_l not in ("dxf", "dwg"):
            raise ValueError(f"Định dạng xuất không hợp lệ: {fmt} (chỉ hỗ trợ 'dxf' hoặc 'dwg').")

        outer_pts: List[List[float]] = cad_geom.get("outer_smoothed", [])
        holes_list: List[Dict[str, Any]] = cad_geom.get("holes_smoothed", [])
        metrics: Optional[Dict[str, Any]] = cad_geom.get("metrics")

        if len(outer_pts) < 3 or metrics is None:
            raise RuntimeError("Không có biên dạng hợp lệ để xuất CAD.")

        bbox = metrics["measured_bbox_mm"]
        shift_x = bbox["x_min"] if normalize_origin else 0.0
        shift_y = bbox["y_min"] if normalize_origin else 0.0

        safe_code = "".join(ch if (ch.isalnum() or ch in "-_") else "_" for ch in (custom_filename or setup.pattern_code))
        if not safe_code.upper().startswith("LAK"):
            safe_code = f"LAK_{safe_code}"
        ts_tag = time.strftime("%Y%m%d_%H%M%S")
        stem = f"{safe_code}_1to1_{ts_tag}"
        dxf_path = os.path.join(LAK_EXPORT_DIR, f"{stem}.dxf")
        dwg_path = os.path.join(LAK_EXPORT_DIR, f"{stem}.dwg")

        doc = ezdxf.new("R2010")
        doc.header["$INSUNITS"] = 4   # 4 = Millimeters (1:1 AutoCAD Metric)
        doc.header["$MEASUREMENT"] = 1

        outer_color = 4 if "plastic" in setup.material else 30
        doc.layers.add("LAK_OUTER_CONTOUR", color=outer_color)
        doc.layers.add("LAK_INNER_HOLES", color=1)
        doc.layers.add("LAK_BOUNDING_BOX", color=8)
        doc.layers.add("LAK_TITLE_INFO", color=3)

        msp = doc.modelspace()

        # 1. Outer 1:1 closed LWPOLYLINE
        o_shifted = [(float(p[0] - shift_x), float(p[1] - shift_y)) for p in outer_pts]
        msp.add_lwpolyline(o_shifted, close=True, dxfattribs={"layer": "LAK_OUTER_CONTOUR"})

        # 2. Enabled inner holes / cutouts
        exported_holes = 0
        for h in holes_list:
            if not h.get("enabled", True):
                continue
            pts_h = h.get("points", [])
            if len(pts_h) >= 3:
                h_shifted = [(float(p[0] - shift_x), float(p[1] - shift_y)) for p in pts_h]
                msp.add_lwpolyline(h_shifted, close=True, dxfattribs={"layer": "LAK_INNER_HOLES"})
                exported_holes += 1

        # 3. Optional Bounding Box & 1:1 Verification Label
        bx0 = bbox["x_min"] - shift_x
        by0 = bbox["y_min"] - shift_y
        bx1 = bbox["x_max"] - shift_x
        by1 = bbox["y_max"] - shift_y
        bw = bbox["width_x"]
        bh = bbox["length_y"]

        if include_bbox_dim:
            msp.add_lwpolyline(
                [(bx0, by0), (bx1, by0), (bx1, by1), (bx0, by1)],
                close=True,
                dxfattribs={"layer": "LAK_BOUNDING_BOX"},
            )
            txt_h = max(6.0, min(16.0, min(bw, bh) * 0.032))
            info_line = (
                f"LAK 1:1 | CODE: {setup.pattern_code} | MAT: {setup.material.upper()} ({setup.thickness_mm:.1f}mm) | "
                f"BBOX: {bw:.2f} x {bh:.2f} mm | AREA: {metrics['net_area_cm2']:.1f} cm2 | HOLES: {exported_holes}"
            )
            msp.add_text(
                info_line,
                dxfattribs={"layer": "LAK_TITLE_INFO", "height": txt_h},
            ).set_placement((bx0, by0 - txt_h * 2.1))

        doc.saveas(dxf_path)

        if fmt_l == "dxf":
            return {
                "ok": True,
                "format": "DXF",
                "filename": os.path.basename(dxf_path),
                "filepath": dxf_path,
                "download_url": f"/api/lak/exports/{os.path.basename(dxf_path)}",
                "size_bytes": os.path.getsize(dxf_path),
                "message": f"Đã xuất thành công bản vẽ AutoCAD R2010 DXF tỉ lệ 1:1 ({os.path.basename(dxf_path)}).",
            }

        # Native Binary DWG Conversion Pipeline
        backends = self.detect_dwg_backends()
        converted_ok = False
        conv_err = ""

        # Priority 1: Custom converter binary (dxf2dwg or ODAFileConverter)
        custom_bin = backends["custom_path"]
        if custom_bin:
            converted_ok, conv_err = self._run_external_dwg_converter(custom_bin, dxf_path, dwg_path, doc)

        # Priority 2: LibreDWG `dxf2dwg`
        if not converted_ok and backends["dxf2dwg_path"]:
            converted_ok, conv_err = self._run_dxf2dwg(backends["dxf2dwg_path"], dxf_path, dwg_path)

        # Priority 3: ODA File Converter
        if not converted_ok and (backends["oda_path"] or backends["dwg_binary_ready"]):
            converted_ok, conv_err = self._run_odafc(backends["oda_path"], dxf_path, dwg_path, doc)

        if converted_ok and os.path.exists(dwg_path):
            return {
                "ok": True,
                "format": "DWG",
                "filename": os.path.basename(dwg_path),
                "filepath": dwg_path,
                "companion_dxf": os.path.basename(dxf_path),
                "download_url": f"/api/lak/exports/{os.path.basename(dwg_path)}",
                "size_bytes": os.path.getsize(dwg_path),
                "message": f"Đã xuất thành công file AutoCAD Binary DWG tỉ lệ 1:1 ({os.path.basename(dwg_path)}).",
            }

        # Honest fallback: return companion 1:1 AutoCAD R2010 DXF + clear converter setup prompt
        return {
            "ok": False,
            "format": "DWG_CONVERTER_MISSING",
            "fallback_dxf_filename": os.path.basename(dxf_path),
            "fallback_dxf_filepath": dxf_path,
            "fallback_download_url": f"/api/lak/exports/{os.path.basename(dxf_path)}",
            "install_hint_pi": backends["install_hint_pi"],
            "install_hint_win": backends["install_hint_win"],
            "detail": conv_err or "Chưa tìm thấy bộ chuyển nhị phân LibreDWG (dxf2dwg) hoặc ODA File Converter trên máy này.",
            "message": (
                f"Đã lưu sẵn bản vẽ chuẩn AutoCAD R2010 1:1 '{os.path.basename(dxf_path)}' (mở trực tiếp 100% trong AutoCAD). "
                "Để xuất trực tiếp định dạng nhị phân .DWG, hãy cài LibreDWG ('sudo apt install libredwg-tools' trên Pi) "
                "hoặc chọn đường dẫn ODAFileConverter.exe trong mục Cài đặt LAK."
            ),
        }

    def _run_dxf2dwg(self, bin_path: str, dxf_path: str, dwg_path: str) -> Tuple[bool, str]:
        try:
            res = subprocess.run(
                [bin_path, "-y", "-o", dwg_path, dxf_path],
                capture_output=True, text=True, timeout=30
            )
            if res.returncode == 0 and os.path.exists(dwg_path):
                return True, ""
            return False, (res.stderr or res.stdout or "dxf2dwg failed").strip()
        except Exception as exc:
            return False, str(exc)

    def _run_odafc(self, oda_bin: Optional[str], dxf_path: str, dwg_path: str, doc: Any) -> Tuple[bool, str]:
        try:
            if HAS_EZDXF_ODAFC:
                if oda_bin:
                    odafc.win_exec_path = oda_bin
                    odafc.unix_exec_path = oda_bin
                odafc.export_dwg(doc, dwg_path, version="R2010", replace=True)
                if os.path.exists(dwg_path):
                    return True, ""
            if oda_bin and os.path.exists(oda_bin):
                in_dir = os.path.dirname(dxf_path)
                fname = os.path.basename(dxf_path)
                res = subprocess.run(
                    [oda_bin, in_dir, in_dir, "ACAD2010", "DWG", "0", "1", fname],
                    capture_output=True, text=True, timeout=40
                )
                if res.returncode == 0 and os.path.exists(dwg_path):
                    return True, ""
                return False, (res.stderr or res.stdout or "ODAFileConverter failed").strip()
            return False, "ODAFileConverter not found"
        except Exception as exc:
            return False, str(exc)

    def _run_external_dwg_converter(self, bin_path: str, dxf_path: str, dwg_path: str, doc: Any) -> Tuple[bool, str]:
        low = os.path.basename(bin_path).lower()
        if "dxf2dwg" in low:
            return self._run_dxf2dwg(bin_path, dxf_path, dwg_path)
        return self._run_odafc(bin_path, dxf_path, dwg_path, doc)
