"""Cấu trúc đề thi tốt nghiệp THPT theo Chương trình GDPT 2018 (áp dụng từ 2025).

Ba dạng câu hỏi:
  - Phần I  : Trắc nghiệm nhiều lựa chọn (4 phương án A, B, C, D) – mỗi câu 0,25 điểm.
  - Phần II : Trắc nghiệm Đúng/Sai (mỗi câu 4 ý a, b, c, d).
              Đúng 1 ý: 0,1đ; 2 ý: 0,25đ; 3 ý: 0,5đ; 4 ý: 1,0đ.
  - Phần III: Trắc nghiệm trả lời ngắn (điền số, tối đa 4 ký tự).
"""
from __future__ import annotations

from dataclasses import dataclass, asdict

MCQ = "mcq"      # Phần I
TF = "tf"        # Phần II
SHORT = "short"  # Phần III

PART_OF_TYPE = {MCQ: 1, TF: 2, SHORT: 3}
TYPE_OF_PART = {1: MCQ, 2: TF, 3: SHORT}

# Thang điểm Phần II theo số ý trả lời đúng trong một câu
TF_SCORE_TABLE = {0: 0.0, 1: 0.1, 2: 0.25, 3: 0.5, 4: 1.0}


@dataclass(frozen=True)
class SubjectStructure:
    code: str
    name: str            # Tên hiển thị
    exam_name: str       # Tên in trên đề (in hoa)
    minutes: int
    n_mcq: int
    n_tf: int
    n_short: int
    mcq_point: float = 0.25
    short_point: float = 0.0

    def to_dict(self) -> dict:
        d = asdict(self)
        d["max_score"] = round(self.n_mcq * self.mcq_point + self.n_tf * 1.0
                               + self.n_short * self.short_point, 2)
        return d


SUBJECTS: dict[str, SubjectStructure] = {s.code: s for s in [
    SubjectStructure("toan", "Toán", "TOÁN", 90, 12, 4, 6, 0.25, 0.5),
    SubjectStructure("vatli", "Vật lí", "VẬT LÍ", 50, 18, 4, 6, 0.25, 0.25),
    SubjectStructure("hoahoc", "Hóa học", "HÓA HỌC", 50, 18, 4, 6, 0.25, 0.25),
    SubjectStructure("sinhhoc", "Sinh học", "SINH HỌC", 50, 18, 4, 6, 0.25, 0.25),
    SubjectStructure("lichsu", "Lịch sử", "LỊCH SỬ", 50, 24, 4, 0),
    SubjectStructure("diali", "Địa lí", "ĐỊA LÍ", 50, 24, 4, 0),
    SubjectStructure("gdktpl", "Giáo dục kinh tế và pháp luật",
                     "GIÁO DỤC KINH TẾ VÀ PHÁP LUẬT", 50, 24, 4, 0),
    SubjectStructure("tinhoc", "Tin học", "TIN HỌC", 50, 24, 4, 0),
    SubjectStructure("congnghe_cn", "Công nghệ (Công nghiệp)",
                     "CÔNG NGHỆ – CÔNG NGHIỆP", 50, 24, 4, 0),
    SubjectStructure("congnghe_nn", "Công nghệ (Nông nghiệp)",
                     "CÔNG NGHỆ – NÔNG NGHIỆP", 50, 24, 4, 0),
    SubjectStructure("tienganh", "Tiếng Anh", "TIẾNG ANH", 50, 40, 0, 0),
    SubjectStructure("custom", "Tùy chỉnh (theo số câu trong file)", "", 50, 0, 0, 0, 0.25, 0.25),
]}

# Giới hạn của phiếu trả lời chuẩn do hệ thống in ra
SHEET_MAX = {MCQ: 40, TF: 8, SHORT: 6}


def get_subject(code: str) -> SubjectStructure:
    if code not in SUBJECTS:
        raise KeyError(f"Môn học không hợp lệ: {code}")
    return SUBJECTS[code]


def tf_score(n_correct: int) -> float:
    return TF_SCORE_TABLE.get(n_correct, 0.0)
