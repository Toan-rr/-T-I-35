# LogicSynth — trình tổng hợp mạch logic tổ hợp

Bài tập lớn học phần **Toán rời rạc** – Trường Đại học Việt Nhật, ĐHQGHN. **Đề tài 35** (Nhóm F: Đại số logic).

LogicSynth nhận hàm Boole (một hay nhiều đầu ra, có điều kiện không xác định) dưới dạng minterm, bảng chân lý,
biểu thức hoặc tệp PLA; tìm dạng **tổng các tích / tích các tổng tối thiểu** (Quine–McCluskey + Petrick + nhánh cận,
có chứng nhận LB/UB); ánh xạ sang thư viện **AND/OR/NOT, chỉ NAND hoặc chỉ NOR**; vẽ **bìa Karnaugh** và **sơ đồ mạch**;
xuất **Verilog** kèm testbench vét cạn; và **kiểm chứng mọi mạch trên toàn bộ bảng chân lý**.
Hướng mở rộng: phát hiện hazard tĩnh-1, dạng không chạy đua tối thiểu và mô phỏng dạng sóng.

## Cài đặt và chạy

```bash
python -m venv .venv && source .venv/bin/activate      # Python >= 3.10
pip install -r requirements.txt
uvicorn logicsynth_api.app:app --port 8000             # mở http://localhost:8000
```

Hoặc Docker: `docker build -t logicsynth . && docker run -p 8000:8000 logicsynth`.
Giao diện web cũng chạy được không cần máy chủ: khi không có API, trang tự nạp Pyodide và chạy chính thư viện
Python trong trình duyệt (thư mục `py/` cạnh `index.html`).

## Dòng lệnh

```bash
python -m logicsynth.cli -n 4 -m 0,1,4-7,13-15
python -m logicsynth.cli -e "s = a^b^c; co = ab+ac+bc" --single-letter --library nor
python -m logicsynth.cli --pla data/mcnc/rd53.pla --verilog rd53.v --testbench tb.v
```

## Cấu trúc

| Thư mục | Nội dung |
|---|---|
| `logicsynth/` | Thư viện lõi, chỉ dùng thư viện chuẩn: `qm.py`, `cover.py`, `minimize.py`, `netlist.py`, `parser.py`, `kmap.py`, `verilog.py`, `hazard.py`, … |
| `logicsynth_api/` | Lớp dịch vụ (`handlers.py`, dùng chung cho FastAPI và Pyodide) và REST API (`app.py`) |
| `web/` | Giao diện web một trang |
| `tests/` | 85 ca kiểm thử: đơn vị, đối chứng vét cạn (`oracles.py`), Hypothesis, API |
| `bench/` | `run_experiments.py` (thực nghiệm, hạt giống cố định), `make_figures.py`, `results/` |
| `lean/` | Hình thức hóa Lean 4 (core, không cần Mathlib) |
| `docs/report/` | Báo cáo LaTeX (biên dịch: `latexmk -xelatex main.tex`) |
| `data/mcnc/` | 30 mạch chuẩn MCNC dạng PLA (kho espresso-logic, giấy phép MIT) |

## Kiểm thử, thực nghiệm, CI

```bash
make test        # pytest + Hypothesis
make cov         # độ phủ nhánh (ngưỡng 85%; hiện 98%)
make mypy        # kiểm tra kiểu tĩnh
make mutation    # mutmut trên logicsynth/cover.py
make bench       # chạy lại toàn bộ thực nghiệm -> bench/results/*.json
make figures     # vẽ lại biểu đồ -> docs/figures/*.pdf
cd lean && lake build
```

`.github/workflows/ci.yml` chạy mypy, kiểm thử + ngưỡng độ phủ, kiểm thử đột biến và `lake build`.

## Thư viện dùng để đối chứng (không thuộc lõi)

pyeda (Espresso), yowasp-yosys (chứng minh tương đương Verilog), NetworkX không dùng. FastAPI/uvicorn chỉ ở lớp dịch vụ.
