"""Generate a faithful 1-to-1 Vietnamese translation of the Springer LNCS Word paper
(`paper/Springer_LNCS_Paper_VI.docx`) preserving exact Springer LNCS layout (12.2 x 19.3 cm),
Times New Roman typography, embedded 300-DPI figures, verified JSON numbers, and 20/20 citations."""

import json
import sys
from pathlib import Path
import docx
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.shared import Cm, Pt

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from paper.generate_springer_lncs_docx import (
    BLACK,
    DARK_GRAY,
    FIG1_PNG,
    FIG2_PNG,
    FONT_NAME,
    PAPER_DIR,
    REFERENCES,
    REF_INDEX,
    add_equation,
    add_lncs_table as _add_lncs_table_en,
    add_lncs_figure as _add_lncs_figure_en,
    add_page_number_field,
    add_rich_paragraph,
    add_run_styled,
    add_section,
    add_subsection,
)

OUT_DOCX_VI = PAPER_DIR / "Springer_LNCS_Paper_VI.docx"
CITED_VI: set[str] = set()


def add_lncs_table(*args, **kwargs):
    kwargs.setdefault("label_prefix", "Bảng")
    return _add_lncs_table_en(*args, **kwargs)


def add_lncs_figure(*args, **kwargs):
    kwargs.setdefault("label_prefix", "Hình")
    return _add_lncs_figure_en(*args, **kwargs)


def cite(*keys: str) -> str:
    nums = []
    for k in keys:
        if k not in REF_INDEX:
            raise KeyError(f"Unknown citation key: {k}")
        CITED_VI.add(k)
        nums.append(REF_INDEX[k])
    nums.sort()
    return "[" + ", ".join(str(n) for n in nums) + "]"


def build_springer_lncs_docx_vi():
    _module_rich_p = globals()["add_rich_paragraph"]

    def add_rich_paragraph(*args, **kwargs):
        kwargs.setdefault("line_spacing", 0.956)
        kwargs.setdefault("space_after", 1.65)
        return _module_rich_p(*args, **kwargs)

    d120 = json.loads((PROJECT_ROOT / "results" / "rq1_rq2_rq3_evaluation_tables.json").read_text(encoding="utf-8"))
    d27 = json.loads((PROJECT_ROOT / "results" / "qwen3_8_27b_evaluation_tables.json").read_text(encoding="utf-8"))
    d20 = json.loads((PROJECT_ROOT / "results" / "gpt_oss_20b_evaluation_tables.json").read_text(encoding="utf-8"))
    dt2d = json.loads((PROJECT_ROOT / "results" / "public_text2declare_benchmark.json").read_text(encoding="utf-8"))
    dv12 = json.loads((PROJECT_ROOT / "results" / "public_v1_v2_benchmark.json").read_text(encoding="utf-8"))
    daud = json.loads((PROJECT_ROOT / "results" / "real_vs_injected_audit.json").read_text(encoding="utf-8"))
    dbpa = json.loads((PROJECT_ROOT / "results" / "behavioral_ablation_and_sensitivity.json").read_text(encoding="utf-8"))
    dv2 = json.loads((PROJECT_ROOT / "results" / "declare_profile_v2_evaluation.json").read_text(encoding="utf-8"))
    dfpa = json.loads((PROJECT_ROOT / "results" / "declare_faithful_profile_audit.json").read_text(encoding="utf-8"))

    doc = docx.Document()

    # Exact Springer LNCS geometry (A4, 12.2 x 19.3 cm text area)
    sec = doc.sections[0]
    sec.page_width = Cm(21.0)
    sec.page_height = Cm(29.7)
    sec.top_margin = Cm(5.2)
    sec.bottom_margin = Cm(5.2)
    sec.left_margin = Cm(4.4)
    sec.right_margin = Cm(4.4)
    sec.header_distance = Cm(3.8)
    sec.different_first_page_header_footer = True

    hdr = sec.header
    hp = hdr.paragraphs[0]
    hp.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    add_run_styled(hp, "Biên dịch Deontic Hướng Hành vi cho Kiểm tra Tuân thủ Quy trình    ", size=9.0, italic=True, color=DARK_GRAY)
    r_pg = add_run_styled(hp, "", size=9.0, color=DARK_GRAY)
    add_page_number_field(r_pg)

    normal = doc.styles["Normal"]
    normal.font.name = FONT_NAME
    normal.font.size = Pt(10.0)
    normal.font.color.rgb = BLACK

    # =========================================================================
    # TIÊU ĐỀ, TÁC GIẢ, ĐƠN VỊ, TÓM TẮT & TỪ KHÓA
    # =========================================================================
    p_title = doc.add_paragraph()
    p_title.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_title.paragraph_format.space_before = Pt(0)
    p_title.paragraph_format.space_after = Pt(3.5)
    p_title.paragraph_format.line_spacing = 1.10
    add_run_styled(
        p_title,
        "Biên dịch Deontic Hướng Hành vi và Thẩm định Phản thực tế cho Kiểm tra Tuân thủ Quy trình Kinh doanh",
        size=13.5, bold=True
    )

    p_auth = doc.add_paragraph()
    p_auth.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_auth.paragraph_format.space_before = Pt(0)
    p_auth.paragraph_format.space_after = Pt(1.5)
    add_run_styled(p_auth, "Tác giả Ẩn danh", size=10.0)
    add_run_styled(p_auth, "1", size=9.0, sup=True)

    p_inst = doc.add_paragraph()
    p_inst.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_inst.paragraph_format.space_before = Pt(0)
    p_inst.paragraph_format.space_after = Pt(3.5)
    p_inst.paragraph_format.line_spacing = 1.00
    add_run_styled(p_inst, "1", size=8.0, sup=True)
    add_run_styled(p_inst, " Cơ quan Nghiên cứu Ẩn danh (Bản nộp Phản biện Ẩn danh Hai chiều)\n", size=9.0)
    add_run_styled(p_inst, "anonymous@institution.org", size=8.5, font_name="Consolas")

    add_rich_paragraph(
        doc,
        [
            ("Tóm tắt. ", "b"),
            "Tự động hóa kiểm tra tuân thủ quy trình kinh doanh từ văn bản pháp luật trên nhật ký sự kiện thực tế đòi hỏi thu hẹp khoảng cách giữa văn phong pháp lý và logic thời gian hình thức. Các phương pháp dùng Mô hình Ngôn ngữ Lớn (LLM) trực tiếp thường gặp ảo giác ngưỡng số, đảo ngược quan hệ thời gian, giải trình không kiểm chứng được và xử lý kém điều khoản miễn trừ. Chúng tôi đề xuất một ",
            ("Quy trình Tượng trưng – Nơ-ron Deontic Hướng Hành vi", "i"),
            " biên dịch điều khoản luật nguyên tử đơn mệnh đề qua biểu diễn trung gian (",
            ("Deontic PIM", "i"),
            ") sang ràng buộc DECLARE thực thi được, dẫn hướng bởi Hồ sơ Hành vi không hạn giờ theo ngữ nghĩa DECLARE dưới cơ chế Cảnh báo Ưu tiên Nguồn Chuẩn tắc. Bộ Thẩm định Đột biến Vết Phản thực tế kiểm chứng quy tắc qua kịch bản đột biến tuân thủ và vi phạm cùng giám khảo ngữ nghĩa ẩn công thức trong vòng lặp sửa lỗi hữu hạn lấy cảm hứng từ CEGIS, còn chốt an toàn tri thức (Φ) phân tách ENTAILED, CONTRADICTED và nhãn từ chối phân loại BASELESS kèm kiểm tra Độ trung thực Bằng chứng Kiểm toán Liên hợp. Trên ba LLM mở (20B–120B) với bộ chuẩn Chỉ thị EU 2008/48/EC và BPI Challenge 2017 (31.411 hồ sơ đã hoàn tất), hệ thống đạt 100,0% xử lý phân giải với 0% crash, 100,0% phát hiện bẫy vết Φ, 0,0% đảo chiều, kiểm chứng tượng trưng 4,2 ms/vết và Macro-F1 tập ẩn 0,8391 (+0,1938 so với LLM-to-DECLARE đơn lượt, 0,8716 F1 trên vết thực nguyên bản và 92,47% độ chính xác trên các quy tắc khớp pha). Trên ba bộ chuẩn công khai (",
            ("Text2Declare", "i"),
            ", V1 và V2) với gpt-oss-120b không tinh chỉnh GPU, Deontic PIM đạt 0,0% đảo chiều trên cả 231 ràng buộc nhị nguyên và 97,78% độ đúng mẫu trên V2, mang lại +6,67 điểm phần trăm lợi ích kiến trúc thuần túy so với Direct AST cùng mô hình nền có gợi ý quyền cho phép.",
        ],
        size=8.9, left_indent_cm=0.9, right_indent_cm=0.9, space_after=2.5, line_spacing=0.96
    )

    add_rich_paragraph(
        doc,
        [
            ("Từ khóa: ", "b"),
            "AI Tượng trưng – Nơ-ron · Tuân thủ Quy trình Kinh doanh · Kỹ nghệ Hướng mô hình Deontic · DECLARE · Thẩm định Phản thực tế.",
        ],
        size=8.9, align=WD_ALIGN_PARAGRAPH.LEFT, left_indent_cm=0.9, right_indent_cm=0.9, space_after=3.5, line_spacing=0.96
    )

    # =========================================================================
    # 1. GIỚI THIỆU
    # =========================================================================
    add_section(doc, "1", "Giới thiệu")

    add_rich_paragraph(
        doc,
        [
            "Các tổ chức trong lĩnh vực chịu quản lý chặt như ngân hàng và hành chính công phải kiểm toán hàng chục nghìn vết thực thi quy trình đã hoàn tất theo văn bản pháp luật phức tạp ",
            cite("vanderaalst2016process"),
            ". Các ngôn ngữ khai báo như DECLARE ", cite("pesic2007declare"),
            ", đặt nền tảng trên Logic Thời gian Tuyến tính trên Vết Hữu hạn (LTL", ("f", "sub"), ") ", cite("degiacomo2013ltlf"),
            ", cho phép hậu kiểm tất định trên nhật ký sự kiện ", cite("donadello2022declare4py"),
            ", nhưng chuyển dịch thủ công điều luật sang ràng buộc hình thức rất tốn kém và dễ sai sót. Kết hợp Mô hình Ngôn ngữ Lớn (LLM) với RAG ", cite("lewis2020rag"),
            " tăng tốc diễn giải văn bản, song kiểm toán trực tiếp bằng LLM vẫn mắc bốn lỗi độ tin cậy: (i) ",
            ("đảo chiều chuẩn tắc", "i"), ", dịch nhầm quyền tùy ý thành nghĩa vụ bắt buộc; (ii) ",
            ("tổng hợp không neo nhật ký", "i"), ", sinh hoạt động, cạnh hoặc thuộc tính bất khả thi; (iii) ",
            ("ảo giác ngưỡng số và phạm vi", "i"), " trên điều khoản miễn trừ hoặc vết thiếu dữ kiện; và (iv) ",
            ("giải trình không kiểm chứng được", "i"), " do thiếu neo trích dẫn vào nhật ký.",
        ],
        first_indent_cm=0.0
    )

    add_rich_paragraph(
        doc,
        [
            "Chúng tôi kiểm chứng trên Chỉ thị Tín dụng Tiêu dùng EU 2008/48/EC ", cite("eu2008directive"),
            " ghép nhật ký hồ sơ vay Hà Lan 2016–2017 BPI Challenge 2017 ", cite("vandongen2017bpic"),
            ", lưu ý luật chuyển hóa quốc gia áp dụng trong thực tiễn và Chỉ thị (EU) 2023/2225 ", cite("eu2023directive"),
            " bãi bỏ 2008/48/EC cho hợp đồng mới từ ngày 20/11/2026. Vì nhật ký sự kiện chỉ ghi chuyển tiếp CNTT cấp hồ sơ ứng dụng mà không lưu thực chất pháp lý hay tương quan OfferID liên đề nghị, chúng tôi phân tách ba tầng neo pháp lý trình bày chi tiết tại Mục 4: ",
            ("vận hành hóa khớp pha cấp ứng dụng", "i"),
            " (16 trên 22 quy tắc chuẩn tắc, như Điều 8(1) R17 và Điều 5(1) R07 đóng vai trò chỉ báo thứ tự quan sát được trên log); ",
            ("chỉ báo workflow và đại diện hủy", "i"),
            " (sáu quy tắc gồm chỉ báo nhất quán workflow R05 cùng năm đại diện hủy tiền giải ngân); và ",
            ("minh họa khái niệm chuẩn tắc", "i"),
            ", như quyền rút 14 ngày ở Điều 14(1) minh họa cho quyền tùy ý gắn sự kiện kích hoạt mà không tuyên bố kiểm toán pháp lý Điều 14(1) thực tế.",
        ],
        first_indent_cm=0.4
    )

    add_rich_paragraph(
        doc,
        [
            "Nghiên cứu trả lời ba câu hỏi. ",
            ("RQ1:", "i"), " Biên dịch Deontic hướng hành vi và thẩm định phản thực tế giảm lỗi đảo chiều và sai lệch quy tắc ở mức nào? ",
            ("RQ2:", "i"), " Trình biên dịch Deontic, Hồ sơ Hành vi và vòng lặp tự sửa hữu hạn đóng góp riêng rẽ ra sao vào độ chính xác 3 trạng thái trên nhiều quy mô mô hình (20B–120B), đồng thời hệ thống tích hợp đạt tốc độ kiểm chứng và Độ trung thực Bằng chứng Kiểm toán Liên hợp nào? ",
            ("RQ3:", "i"), " Trình biên dịch Deontic PIM từ vựng mở tổng quát hóa ra sao ngoài miền tài chính trên các bộ chuẩn công khai với 0 giờ tinh chỉnh GPU?",
        ],
        first_indent_cm=0.4
    )

    add_rich_paragraph(
        doc,
        [
            "Ba đóng góp chính của bài báo gồm: (1) ",
            ("Trình biên dịch Deontic Hướng Hành vi", "i"),
            " lấy cảm hứng từ Kỹ nghệ Hướng mô hình ", cite("schmidt2006mde"),
            " và logic chuẩn tắc ", cite("governatori2005deontic"),
            ", tách trích xuất Deontic PIM nguyên tử khỏi biên dịch DECLARE tất định dẫn hướng bởi Hồ sơ Hành vi theo ngữ nghĩa DECLARE ", cite("weidlich2011behavioral"),
            " dưới cơ chế Cảnh báo Ưu tiên Nguồn Chuẩn tắc, giải quyết bài toán phản hồi nhật ký (RQ3) của Gianola và Zerva ", cite("gianola2025compliance"),
            "; (2) ", ("Thẩm định Phản thực tế và Chốt An toàn Φ", "i"),
            ", kết hợp chốt thực thể số/đơn vị và bộ đột biến vết (τ", ("+", "sup"), "/τ", ("−", "sup"),
            "/Case C) cùng giám khảo ẩn công thức trong vòng lặp sửa lỗi lấy cảm hứng từ CEGIS ", cite("solarlezama2008cegis"),
            ", tiếp nối bởi chốt an toàn tri thức Φ khớp vai trò kích hoạt và kiểm tra Độ trung thực Bằng chứng Liên hợp; và (3) ",
            ("Đánh giá Thực nghiệm Hai Tầng", "i"),
            " trên 30 quy tắc phân tầng Chỉ thị 2008/48/EC + BPIC 2017 (300 hồ sơ cân bằng trên 3 LLM, tách vết thực/tiêm lỗi và quy tắc khớp pha/đại diện) cùng 295 câu công khai từ ",
            ("Text2Declare", "i"), " ", cite("park2026text2declare"), " và V1/V2 ", cite("vanderaa2019extracting"),
            " kèm thí nghiệm tách biến nhiễu prompt so với kiến trúc.",
        ],
        first_indent_cm=0.4
    )

    # =========================================================================
    # 2. CÁC NGHIÊN CỨU LIÊN QUAN
    # =========================================================================
    add_section(doc, "2", "Các Nghiên cứu Liên quan")

    add_rich_paragraph(
        doc,
        [
            ("Dịch Ngôn ngữ Tự nhiên sang Ràng buộc Khai báo. ", "b"),
            "Nghiên cứu NLP dựa trên luật của van der Aa và cộng sự ", cite("vanderaa2019extracting"),
            " phụ thuộc mẫu cú pháp cứng nên giảm mạnh khi câu diễn đạt đa dạng. Các công trình LLM gần đây gồm Fionda và cộng sự ", cite("fionda2025fluent"),
            " (dịch hai chiều NL↔DECLARE/LTL", ("f", "sub"),
            " trên mô hình tổng hợp, không có nhật ký thực hay bẫy luật), Req2LTL ", cite("ma2025req2ltl"),
            " (phân rã ", ("OnionL", "i"), " sang LTL cho phần mềm phản ứng đạt 88,4% nhưng không dùng hồ sơ hành vi), và ",
            ("Text2Declare", "i"), " ", cite("park2026text2declare"),
            " (tinh chỉnh LoRA các LLM 7B/8B trên 969 cặp câu phủ 11 mẫu DECLARE, cần GPU ≥ 16 GB và không kiểm tra nhật ký).",
        ],
        first_indent_cm=0.0
    )

    add_rich_paragraph(
        doc,
        [
            ("Kiểm tra Tuân thủ Hỗ trợ bởi LLM và Tượng trưng – Nơ-ron. ", "b"),
            "Mustroph và cộng sự ", cite("mustroph2023verifying"),
            " dùng GPT-4 trích xuất mẫu tài nguyên trên nhật ký sự kiện, chưa có biên dịch Deontic PIM, tự sửa quy tắc phản thực tế hay từ chối 3 trạng thái. Gianola và Zerva ", cite("gianola2025compliance"),
            " đề xuất khung lý thuyết LLM+RAG+ký hiệu cho hành chính công và đặt câu hỏi mở (RQ3) về dùng nhật ký làm phản hồi nhưng chưa thực nghiệm. Gần nhất, PC-VERA ", cite("loebbecke2026pcvera"),
            " kết hợp trích xuất AST bằng LLM, kiểm chứng trên Cây Cấu trúc Quy trình (PST) xuất XES và ",
            ("sửa mô hình quy trình", "i"),
            ". Trong khi PC-VERA sửa mô hình quy trình vi phạm, chúng tôi giải quyết chiều bổ trợ là sửa chính công thức luật LLM tổng hợp sai qua hồ sơ hành vi và thẩm định phản thực tế dưới chốt an toàn Φ (Bảng 1).",
        ],
        first_indent_cm=0.4
    )

    add_lncs_table(
        doc,
        table_num=1,
        caption="Định vị kiến trúc so với các nghiên cứu gần đây (2023–2026). Tiêu chí: ✓ cài đặt & đánh giá đầu–cuối; ◐ một phần (bài quan điểm, chỉ tài nguyên, hoặc sửa mô hình quy trình); ✗ chưa có. *Đối sánh định lượng tại Mục 5.4.",
        headers=["Công trình (Năm)", "Luật", "PIM", "0-FT", "Hồ sơ", "Sửa luật", "Log", "3-Val Φ", "XAI"],
        rows=[
            [f"Fionda et al. {cite('fionda2025fluent')} (2025)", "✗", "✗ (LTLf)", "✓", "✗", "✗", "✗", "✗", "✗"],
            [f"Req2LTL {cite('ma2025req2ltl')} (2025)", "✗", "◐ (OnionL)", "✓", "✗", "✗", "✗", "✗", "✗"],
            [f"Text2Declare* {cite('park2026text2declare')} (2026)", "✗", "✗", "✗ (LoRA)", "✗", "✗", "✗", "✗", "✗"],
            [f"Mustroph et al. {cite('mustroph2023verifying')} (2023)", "◐", "◐ (RC)", "✓", "◐ (Res.)", "✗", "✓", "✗", "✗"],
            [f"Gianola & Zerva {cite('gianola2025compliance')} (2025)", "✓ (Pos.)", "◐ (Pos.)", "✓ (Pos.)", "◐ (RQ3)", "✗", "✗", "✗", "◐"],
            [f"PC-VERA {cite('loebbecke2026pcvera')} (2026)", "◐", "◐ (AST)", "✓", "◐ (PST)", "◐ (Sửa QT)", "✓ (XES)", "✗", "◐"],
            ["Hệ thống Đề xuất", "✓", "✓", "✓ (0h)", "✓", "✓ (CF)", "✓", "✓", "✓"],
        ],
        col_widths_cm=[3.55, 1.00, 1.35, 1.15, 1.15, 1.15, 1.05, 0.95, 0.85],
        bold_rows={6},
        midrule_after={5},
        font_size=7.7
    )

    # =========================================================================
    # 3. KHUNG PHƯƠNG PHÁP ĐỀ XUẤT
    # =========================================================================
    add_section(doc, "3", "Khung Phương pháp Đề xuất")

    add_rich_paragraph(
        doc,
        [
            "Hình 1 minh họa kiến trúc bốn giai đoạn kết hợp trình biên dịch Kỹ nghệ Hướng mô hình (MDE) hướng hành vi với thẩm định phản thực tế và chốt an toàn tri thức.",
        ],
        first_indent_cm=0.0
    )

    add_lncs_figure(
        doc,
        fig_num=1,
        img_path=FIG1_PNG,
        caption="Quy trình Tượng trưng – Nơ-ron Deontic Hướng Hành vi 4 giai đoạn minh họa luồng Clauses + B(L) theo ngữ nghĩa DECLARE, cơ chế Cảnh báo Ưu tiên Nguồn Chuẩn tắc, vòng lặp sửa lỗi hữu hạn lấy cảm hứng từ CEGIS (≤ 5 vòng) kèm Giám khảo Ẩn công thức, nhãn từ chối BASELESS phân loại (gồm REPAIR_UNRESOLVED) và ví dụ Điều 8(1) R17 trên BPIC 2017.",
        width_cm=9.2
    )

    add_subsection(doc, "3.1", "Cơ sở Lý thuyết và Hồ sơ Hành vi")
    add_rich_paragraph(
        doc,
        [
            "Chúng tôi xét bài toán kiểm toán tuân thủ hậu kiểm trên một nhật ký sự kiện L gồm các ", ("vết thực thi lịch sử đã hoàn tất", "i"),
            ". Mỗi vết σ lưu một chuỗi sự kiện nghiệp vụ sắp xếp theo thời gian, trong đó từng sự kiện mang nhãn hoạt động thuộc bảng chữ cái quy trình A, dấu thời gian và các thuộc tính tùy chọn thuộc lược đồ X. Khi một thuộc tính chỉ được ghi nhận ở vài bước nhất định (như điểm tín dụng lúc lập đề nghị), giá trị này chỉ lan truyền tiến theo chiều thời gian (forward-fill) và không bao giờ điền ngược, tránh rò rỉ thông tin tương lai. Vì mọi vết trong L đều đã kết thúc, việc thiếu một hoạt động hệ quả bắt buộc ở cuối vết là vi phạm thực sự chứ không phải trạng thái đang chờ.",
        ],
        first_indent_cm=0.0
    )

    add_rich_paragraph(
        doc,
        [
            "Các nghĩa vụ và điều cấm pháp lý được hình thức hóa thành ràng buộc DECLARE mở rộng ", cite("pesic2007declare", "donadello2022declare4py"),
            " trên LTL", ("f", "sub"),
            ". Mỗi ràng buộc gồm mẫu thời gian τ trên cặp hoạt động có thứ tự (a, b) (hoặc hoạt động đơn a), điều kiện dữ liệu tùy chọn g đánh giá trên a (lọc các lần xuất hiện thỏa mãn a",
            ("g", "sub"), "), và thời hạn tùy chọn [0, t", ("max", "sub"),
            "] tính bằng ngày 24 giờ UTC liên tục. Một điểm cốt lõi của ngữ nghĩa DECLARE là ", ("hoạt động kích hoạt (activation)", "i"),
            "—sự kiện khởi phát phép kiểm tra—phụ thuộc vào từng mẫu: các mẫu xuôi như Response, Chain Response, Not Response và Responded Existence kích hoạt tại a để kiểm tra đích b theo sau hoặc đồng hiện; ngược lại, các mẫu ngược như Precedence, Chain Precedence và Not Precedence kích hoạt tại mỗi lần xảy ra b để kiểm tra tiền đề a (có ràng buộc bởi g nếu có); hai mẫu đối xứng Co-Existence và Succession kích hoạt trên cả a lẫn b. Theo ngữ nghĩa chuẩn LTL",
            ("f", "sub"), ", mỗi lần kích hoạt trong Precedence ghép với tiền đề gần nhất trước đó, còn trong Response ghép với đích sớm nhất sau đó. Các vết được đánh giá ở cấp hồ sơ ứng dụng, chưa tương quan đối tượng theo OfferID (Mục 6.2).",
        ],
        first_indent_cm=0.4
    )

    add_rich_paragraph(
        doc,
        [
            "Trước khi gọi LLM, Giai đoạn 1 tách đoạn văn bản luật và khai phá tất định ",
            ("Hồ sơ Hành vi mức hoạt động không hạn giờ theo ngữ nghĩa DECLARE", "i"),
            " B(L) trên toàn bộ các vết đã hoàn tất (mở rộng ", cite("weidlich2011behavioral"),
            ") mà không dùng từ khóa pháp lý. Thay vì dựa vào thứ tự lần xuất hiện đầu tiên—vốn dễ sai trên luồng lặp như B → A → B—B(L) tổng hợp bốn nhóm thống kê nhật ký: (i) ",
            ("tỷ lệ hỗ trợ thứ tự mức lần xuất hiện", "i"), " đo tần suất b có a đứng trước bất kỳ (Sup", ("Prec", "sub"),
            ") hay liền kề (Sup", ("ChPrec", "sub"), "), và tần suất a có b theo sau bất kỳ (Sup", ("Resp", "sub"),
            ") hay liền kề (Sup", ("ChResp", "sub"), "); (ii) ",
            ("đồng xuất hiện không thứ tự mức hồ sơ", "i"), " P", ("co", "sub"), "(b|a) và P", ("co", "sub"), "(a|b); (iii) ",
            ("tỷ lệ đơn ngôi theo vết", "i"), " phản ánh mức độ xuất hiện, vị trí đầu/cuối vết và tính xuất hiện tối đa một lần; cùng (iv) ",
            ("mức khả dụng nhân quả của thuộc tính", "i"), " Avail(a, x) sau forward-fill. B(L) chỉ đóng vai trò tiên nghiệm sàng lọc thực nghiệm, không phải chứng minh pháp lý.",
        ],
        first_indent_cm=0.4
    )

    add_subsection(doc, "3.2", "Biên dịch Deontic PIM")
    add_rich_paragraph(
        doc,
        [
            "Nhắc LLM sinh trực tiếp cú pháp logic thời gian buộc mô hình vừa diễn giải luật vừa chọn mẫu hình thức trong một bước, dễ đảo ngược quyền tùy ý thành nghĩa vụ bắt buộc. Theo tinh thần Kỹ nghệ Hướng mô hình ", cite("schmidt2006mde"),
            ", Giai đoạn 2 tách rời hai tác vụ này. Với truy vấn chính sách q, hệ thống truy xuất top-k đoạn luật bằng BM25 ", cite("robertson2009bm25"),
            ", nạp B(L) làm ngữ cảnh thực nghiệm và gọi LLM ở T = 0,0 (giải mã JSON ràng buộc ngữ pháp) để sinh biểu diễn trung gian nguyên tử đơn mệnh đề (", ("Deontic PIM", "i"), "):",
        ],
        first_indent_cm=0.0
    )

    add_equation(
        doc,
        [("PIM", "b"), " = (art, μ, ρ, a, b, g, t", ("max", "sub"), ", u)"],
        eq_num="1"
    )

    add_rich_paragraph(
        doc,
        [
            "Trong đó art dẫn chiếu điều luật nguồn, μ chọn thái độ chuẩn tắc (nghĩa vụ, điều cấm, quyền cho phép hoặc miễn trừ), ρ chọn quan hệ thời gian trừu tượng (6 quan hệ lược đồ đóng cho kiểm toán tài chính cùng 6 quan hệ từ vựng mở phủ đủ 11 mẫu Text2Declare và Succession; bảng ánh xạ chi tiết tại Bảng S2 Phụ lục), (a, b) gắn cặp hoạt động có thứ tự, g và t",
            ("max", "sub"), " giữ nguyên điều kiện dữ liệu và thời hạn, còn u đánh dấu điều khoản không có cơ sở. Các điều luật đa chủ thể hoặc nhiều ngoại lệ lồng nhau nằm ngoài phạm vi PIM nguyên tử và cần tách trước ở bước tiền xử lý. Một trình biên dịch tất định sau đó hạ PIM xuống Declare4Py AST (Bảng 2) theo bốn nguyên tắc:",
        ],
        first_indent_cm=0.0
    )

    guards = [
        ("1. Biên dịch Thái độ Chuẩn tắc – Thời gian. ",
         "Điều khoản miễn trừ và mệnh đề không có cơ sở tự động từ chối kết luận ngay mà không cần lặp. Quan trọng nhất, khi luật nêu quyền tùy ý gắn điều kiện kích hoạt (“chỉ được làm B sau A”), việc ghép thái độ quyền cho phép với quan hệ tiền đề hoặc phản hồi sẽ biên dịch tất định thành Precedence(a, b) (hoặc Chain Precedence), triệt tiêu lỗi đảo quyền thành nghĩa vụ Response bắt buộc. Quyền tự do không điều kiện không đặt ràng buộc thời gian."),
        ("2. Bất biến Lược đồ Cứng. ",
         "Ràng buộc gọi hoạt động không có trong nhật ký, sai số ngôi, dùng thuộc tính vắng mặt khỏi lược đồ X hoặc thuộc tính chưa khả dụng nhân quả tại hoạt động a (Avail(a, x) = 0) đều không thể thực thi và luôn bị từ chối cứng."),
        ("3. Bộ lọc Sàng lọc Hành vi Không hạn giờ. ",
         "Vì B(L) tiền tính ngoại tuyến không xét điều kiện dữ liệu hay thời hạn, nó đóng vai trò bộ lọc điều kiện cần một chiều, giao phần kiểm chứng chính xác điều kiện và hạn ngày cho Giai đoạn 3. Nhờ tính đơn điệu—thêm điều kiện hay thời hạn chỉ có thể giảm tỷ lệ hỗ trợ—các bộ lọc cho Precedence, Chain Precedence, Existence, Init và End vẫn đúng một chiều khi có guard. Ngược lại, Response, Chain Response, Responded Existence, Co-Existence, AtMostOne và mọi điều cấm không đơn điệu dưới guard nên chỉ sàng lọc khi không có guard. Ngưỡng mẫu tối thiểu tách rạch ròi số lần xuất hiện sự kiện khỏi số hồ sơ (Bảng 2; lưới độ nhạy 12 bộ lọc tại Bảng S1 Phụ lục). Trên Not Precedence(a, b), mâu thuẫn điều cấm trực tiếp được tách khỏi Cảnh báo Chi phối Ngược chiều (Reverse-Order Dominance Warning) nhằm chẩn đoán khả năng đảo nhầm hai tham số thay vì lỗi rỗng."),
        ("4. Cơ chế Cảnh báo Ưu tiên Nguồn Chuẩn tắc. ",
         "Doanh nghiệp có thể vi phạm luật có hệ thống (ví dụ trên 99,5% hồ sơ), nên hành vi quá khứ trong nhật ký không bao giờ được phủ quyết quy phạm văn bản. Ở chế độ cảnh báo, bộ lọc chỉ phát cảnh báo mềm yêu cầu LLM rà soát lại điều luật; nếu LLM tái khẳng định cùng quy phạm ở vòng kế tiếp, trình biên dịch ghi nhận Normative Priority Override và chuyển sang Giai đoạn 3. Vì cùng mô hình tự tái khẳng định, ghi đè chỉ đóng vai trò giảm báo động giả chứ không thay kiểm chứng độc lập."),
    ]
    for pref, txt in guards:
        add_rich_paragraph(doc, [(pref, "b"), txt], left_indent_cm=0.32, space_after=1.4)

    add_lncs_table(
        doc,
        table_num=2,
        caption="Quy tắc biên dịch tất định Deontic PIM → DECLARE (hoạt động kích hoạt [act:]) và bộ lọc sàng lọc mức hoạt động không hạn giờ (τ = 0,01; sự kiện: n_occ ≥ 100 ∧ n_case ≥ 50; hồ sơ: n_case ≥ 100; điều cấm: n_prohib = 1.000). Bộ lọc không đơn điệu chỉ chạy khi g = ∅; kiểm chứng chính xác guard và hạn ngày chạy ở Giai đoạn 3.",
        headers=["PIM (μ, ρ)", "DECLARE PSM [act:]", "Vi phạm LTLf", "Bộ lọc Sàng lọc Mức Hoạt động Không hạn giờ (Đơn vị)"],
        rows=[
            ["OBL./PERM., PREREQ.", "Precedence(a, b) [b]", "b thiếu a_g trước", "Sup_Prec(a, b) ≤ 0,01 (occ(b)≥100, c≥50)"],
            ["OBL./PERM., IMM. PR.", "Chain Prec.(a, b) [b]", "b !liền sau a_g", "Sup_ChPrec(a, b) ≤ 0,01 (occ(b)≥100, c≥50)"],
            ["OBL., RESPONSE", "Response(a, b) [a]", "a_g thiếu b sau", "g=∅: Sup_Resp(a, b) ≤ 0,01 (occ(a)≥100, c≥50)"],
            ["OBL., IMM. RESP.", "Chain Resp.(a, b) [a]", "a_g !liền trước b", "g=∅: Sup_ChResp(a, b) ≤ 0,01 (occ(a)≥100, c≥50)"],
            ["OBL., RESP.-EX.", "Resp.Ex.(a, b) [a]", "a_g thiếu b", "g=∅: P_co(b|a) ≤ 0,01 (cases(a) ≥ 100)"],
            ["OBL., CO-EXIST.", "Co-Existence(a, b) [a,b]", "a_g/b đơn lẻ", "g=∅: min(P_co(b|a), P_co(a|b)) ≤ 0,01 (c ≥ 100)"],
            ["OBL., SUCCESSION", "Succession(a, b) [a,b]", "Sai Prec./Resp.", "Sup_Prec≤0,01 (b) hoặc (g=∅) Sup_Resp≤0,01 (a)"],
            ["PROH., PREREQ.", "Not Prec.(a, b) [b]", "a_g trước b", "Không hạn g=∅: Sup_Prec≥0,99 (occ≥1k, c≥50); RevOrd: ≤0,01∧rev≥0,95"],
            ["PROH., RESPONSE", "Not Resp.(a, b) [a]", "b sau a_g", "Không hạn g=∅: Sup_Resp(a, b) ≥ 0,99 (occ(a)≥1k, c≥50)"],
            ["OBL./PROH., MUTEX", "Not Co-Ex.(a, b) [a,b]", "a_g và b cùng có", "Không hạn g=∅: min(P_co(b|a), P_co(a|b)) ≥ 0,99 (co_c≥1k)"],
            ["OBL./PROH., UNARY", "Ex./Init/End [a]", "Sai tồn tại/biên", "Đơn điệu: Case/Init/EndRate ≤ 0,01 (N_case ≥ 100)"],
            ["OBL./PROH., UNARY", "AtMostOne/Abs. [a]", "Lặp / xuất hiện", "g=∅: AtMostOne≤0,01 (c(a)≥100); Abs. CaseRate≥0,99 (N≥1k)"],
            ["EXEMPT/u/x∉X", "BASELESS không lặp", "Ngoài PV/x∉X", "Cứng: EXEMPT vs. UNSUPPORTED vs. INSUFF_EVID"],
        ],
        col_widths_cm=[2.40, 2.55, 1.95, 5.30],
        left_cols={0, 1, 2, 3},
        bold_rows={0, 7},
        font_size=6.9
    )

    add_subsection(doc, "3.3", "Thẩm định Phản thực tế và Tự sửa")
    add_rich_paragraph(
        doc,
        [
            "Ngay cả một quy tắc vượt qua kiểm tra lược đồ và hành vi vẫn có thể bóp méo tinh thần điều luật—chẳng hạn bịa ra thời hạn không có trong văn bản hoặc chọn nhầm bước cận kề trong quy trình. Giai đoạn 3 do đó áp dụng ",
            ("phản chứng thực nghiệm hữu hạn", "i"), " qua hai lớp kiểm tra bổ trợ trước khi thực thi. Thứ nhất, ",
            ("Chốt Thực thể Số & Đơn vị Nhận biết Lược đồ", "i"), " xác minh mọi thời hạn khác 0 (ngày, tháng, năm) hoặc ngưỡng dữ liệu (tiền tệ EUR, tỷ lệ %, số kỳ) đều khớp cả giá trị lẫn loại đơn vị tương thích trong đoạn luật truy xuất, chặn ảo giác ngưỡng số và lỗi ghép chéo đơn vị (như điền 14 ngày vào số tiền vay). Các điều kiện bằng 0 như CreditScore > 0 được miễn trừ thuần túy như quy ước lược đồ của BPIC 2017 (Mục 4) thay vì ngưỡng luật định.",
        ],
        first_indent_cm=0.0
    )

    add_rich_paragraph(
        doc,
        [
            "Thứ hai, ", ("Thẩm định Đột biến Vết Phản thực tế", "i"),
            " kiểm chứng sự tương khớp ngữ nghĩa khi điều luật có nhiều con số cùng đơn vị hoặc sắc thái chiều thời gian tinh tế. Với mỗi quy tắc ứng viên, toán tử theo mẫu tổng hợp ba kịch bản ngắn: một tình huống tuân thủ τ",
            ("+", "sup"), ", một đột biến vi phạm tối thiểu τ", ("−", "sup"),
            " (bỏ/đảo tiền đề, vượt thời hạn hoặc vượt biên điều kiện), và một phép thử bất đối xứng (Case C, nơi hoạt động a xảy ra nhưng không có b) giúp tách rạch ròi Precedence khỏi Response. Một ",
            ("Giám khảo Ngữ nghĩa Ẩn công thức", "i"),
            "—chỉ đọc đoạn luật và các kịch bản diễn đạt mà không thấy công thức DECLARE (dùng chung LLM nền ở T = 0,0; Mục 6.2)—đánh giá xem τ",
            ("+", "sup"), " có tuân thủ và τ", ("−", "sup"), " có vi phạm điều luật hay không. Ví dụ ở Điều 8(1) R17 (yêu cầu có đề nghị đã chấm điểm trước khi duyệt), Case C mô tả hồ sơ có chấm điểm rồi bị từ chối, xác nhận không phê duyệt vẫn tuân thủ và bác bỏ nghĩa vụ Response. Mọi bất đồng gửi chẩn đoán về Giai đoạn 2 trong ",
            ("vòng lặp sửa lỗi hữu hạn lấy cảm hứng từ CEGIS", "i"), " ", cite("solarlezama2008cegis"),
            " tối đa năm vòng; nếu quá năm vòng vẫn không hội tụ, hệ thống từ chối an toàn dưới mã sửa lỗi chưa phân giải riêng (REPAIR_UNRESOLVED) thay vì gán nhầm là trái luật. Quy tắc đạt chuẩn sau đó được kiểm chứng tất định bằng Declare4Py ", cite("donadello2022declare4py"), ".",
        ],
        first_indent_cm=0.4
    )

    add_subsection(doc, "3.4", "Chốt An toàn Φ và Giải trình")
    add_rich_paragraph(
        doc,
        [
            "Nhật ký sự kiện thực tế thường thiếu thuộc tính tùy chọn hoặc chứa các vết mà quy tắc có điều kiện không hề kích hoạt, khiến phán quyết nhị phân tuân thủ/vi phạm thiếu an toàn. Do đó, chúng tôi dùng ngữ nghĩa tuân thủ ba trạng thái trong đó BASELESS là ",
            ("phán quyết từ chối kết luận", "i"),
            " đi kèm lý do tường minh phân tách bốn tình huống: điều khoản miễn trừ, mệnh đề không có cơ sở pháp lý (trái luật hoặc ảo giác số), sửa lỗi chưa hội tụ (REPAIR_UNRESOLVED sau năm vòng), và thiếu bằng chứng trên vết dưới chốt an toàn tri thức Φ(σ, c).",
        ],
        first_indent_cm=0.0
    )

    add_rich_paragraph(
        doc,
        [
            "Nhất quán tuyệt đối với vai trò kích hoạt ở Mục 3.1 (ma trận quyết định đầy đủ tại Bảng S3 Phụ lục), Φ(σ, c) điều phối đánh giá mức vết theo bốn quy tắc trực quan: (a) nếu thuộc tính bắt buộc không tồn tại trong lược đồ hoặc mang giá trị khuyết/null trên sự kiện liên quan, vết được từ chối do thiếu bằng chứng; (b) với nhóm kích hoạt ngược như Precedence(a[g], b), vết không có b được coi là ENTAILED thỏa mãn rỗng theo chuẩn LTL",
            ("f", "sub"), ", còn vết có b nhưng thiếu tiền đề a đạt chuẩn—kể cả khi giá trị khác null không thỏa điều kiện (như CreditScore = 0)—sẽ kết luận dứt khoát CONTRADICTED; (c) với nhóm kích hoạt xuôi như Response(a[g], b), vết không có a trả ENTAILED rỗng khi không có guard, nhưng từ chối do không áp dụng khi có guard (chính sách tri thức tường minh của Φ thay vì yêu cầu của LTL",
            ("f", "sub"), "); và (d) ràng buộc đơn ngôi đánh giá trực tiếp qua Declare4Py:",
        ],
        first_indent_cm=0.4
    )

    add_equation(
        doc,
        [
            ("Verdict(σ, c) = ", "b"),
            "BASELESS[reason] nếu từ chối hoặc ¬Φ(σ, c);   ENTAILED nếu Φ(σ, c) ∧ σ ⊨ c;   CONTRADICTED nếu Φ(σ, c) ∧ σ ⊭ c"
        ],
        eq_num="2"
    )

    add_rich_paragraph(
        doc,
        [
            "Cuối cùng, mỗi phán quyết được đóng gói thành ", ("Cây Biện minh Tất định", "i"),
            " liên kết số điều luật, công thức DECLARE, dấu thời gian sự kiện, Tập Hiệu chỉnh Tối thiểu (MCS) và phản ví dụ. LLM diễn đạt cây này thành báo cáo kiểm toán dễ đọc ở T = 0,0, đi qua ",
            ("Chốt Hậu kiểm Khóa Trích dẫn", "i"),
            " đối chiếu mã hồ sơ, cực tính phán quyết, trích dẫn điều luật hai chiều và các con số độ lệch thời gian (kèm một lượt tự sửa). Khi đánh giá, Độ trung thực Bằng chứng Kiểm toán Liên hợp được tách thành ba tiêu chí kiểm chứng được: đạt hậu kiểm trích dẫn, khớp nhãn ba trạng thái và trung thực chứng minh tượng trưng (quy tắc tương đương ngữ nghĩa hoặc đúng lý do bẫy).",
        ],
        first_indent_cm=0.0
    )

    # =========================================================================
    # 4. THIẾT KẾ THỰC NGHIỆM
    # =========================================================================
    add_section(doc, "4", "Thiết kế Thực nghiệm")

    add_rich_paragraph(
        doc,
        [
            ("Nhánh 1: Nhật ký Tín dụng Tiêu dùng và Kho Văn bản Luật. ", "b"),
            "Chúng tôi ghép nhật ký hồ sơ vay Hà Lan BPI Challenge 2017 ", cite("vandongen2017bpic"),
            " với Chỉ thị Tín dụng Tiêu dùng châu Âu 2008/48/EC ", cite("eu2008directive"),
            ". Nhật ký gốc gồm 31.509 hồ sơ, hơn 1,2 triệu sự kiện và 26 hoạt động. Loại bỏ 98 hồ sơ chưa kết thúc (chiếm 0,31%, không ca nào thuộc 300 mẫu benchmark) do thiếu trạng thái cuối đã duyệt, hủy hoặc từ chối còn lại 31.411 vết hoàn tất để khai phá hồ sơ hành vi B(L). Các vết được đánh giá ở cấp hồ sơ ứng dụng, chưa tương quan OfferID liên sự kiện dù 27,16% hồ sơ (8.559 trên 31.509) có nhiều đề nghị. Ngoài ra, 64,5% bản ghi tạo đề nghị (27.735 trên 42.995) lưu điểm tín dụng bằng 0 khi chưa có điểm dương. Văn bản Chỉ thị được tách thành 77 đoạn Điều–khoản (trung vị 62 từ) và truy xuất top-5 bằng BM25.",
        ],
        first_indent_cm=0.0
    )

    add_rich_paragraph(
        doc,
        [
            ("Bộ Chuẩn Phân tầng và Kiểm toán Tính toàn vẹn. ", "b"),
            "Chúng tôi biên soạn 30 quy tắc vận hành hóa (R01–R30, phát hành trong Tài liệu Bổ sung ẩn danh appendix_rules_R01_R30.csv và appendix_supplementary_tables.md) và chia thành tập phát triển 15 quy tắc cùng tập kiểm thử ẩn 15 quy tắc (11 quy tắc chuẩn tắc trên 100 vết và 4 quy tắc bẫy đối kháng trên 50 vết), bảo đảm không trùng lặp chữ ký quy tắc hay mã hồ sơ. Mỗi tập cân bằng 50 ca tuân thủ, 50 ca vi phạm và 50 ca từ chối kết luận (tổng 300 hồ sơ). Bảy trong 11 điều khoản của tập ẩn chưa từng xuất hiện ở tập phát triển, còn bốn điều dùng chung nguồn nhưng khác hẳn nghĩa vụ, nhằm kiểm chứng khả năng tổng quát hóa sang quy tắc vận hành hóa chưa từng thấy. Trong 22 quy tắc chuẩn tắc, 16 quy tắc khớp pha cấp ứng dụng, một quy tắc là chỉ báo nhất quán workflow (R05, lưu ý 1.262 trên 42.995 đề nghị trong log không được gửi) và năm quy tắc là đại diện hủy tiền giải ngân; tám quy tắc bẫy tạo 76 ca từ chối mức luật hoặc lược đồ và 24 ca từ chối mức vết Φ. Trong 300 hồ sơ, 224 ca (74,7%) là vết thực nguyên bản và 76 ca (25,3%) là vết tiêm lỗi có kiểm soát. Khai phá lại B(L) sau khi loại toàn bộ 150 hồ sơ tập ẩn (còn 31.312) hoặc cả 300 mẫu benchmark (còn 31.187) không làm thay đổi bất kỳ bộ lọc nào trong cả 12 tập kích hoạt. Chúng tôi đánh giá ba LLM mở qua Groq API ở nhiệt độ 0 với giải mã JSON ràng buộc ngữ pháp—openai/gpt-oss-120b, qwen/qwen3.8-27b (chế độ thuần văn bản, giới hạn 650 token) và openai/gpt-oss-20b—còn thời gian kiểm chứng tượng trưng đo trên một tiến trình CPU Intel 8 nhân chạy Windows 10 và Python 3.13 với Declare4Py.",
        ],
        first_indent_cm=0.4
    )

    add_rich_paragraph(
        doc,
        [
            ("Nhánh 2: Các Bộ Chuẩn Công khai Ngoài miền. ", "b"),
            "Để kiểm chứng tổng quát hóa đa miền không cần tinh chỉnh GPU, chúng tôi bật Deontic PIM từ vựng mở (12 quan hệ phủ đủ 11 mẫu DECLARE) và thẩm định phản thực tế tổng quát trên ba tập chính thức từ gyunamister/text2declare ", cite("park2026text2declare"),
            ": tập kiểm thử Text2Declare (170 câu, 126 ràng buộc nhị nguyên), V1 (80 câu, 65 ràng buộc nhị nguyên) và V2 (45 câu gốc của van der Aa và cộng sự ", cite("vanderaa2019extracting"),
            ", 40 ràng buộc nhị nguyên, giàu quyền cho phép). Chúng tôi giữ đủ 11 mẫu mở trên mọi tập, chọn 11 ví dụ few-shot không trùng lặp hoàn toàn từ tập huấn luyện gốc và chấm nguyên bản bằng constraint_evaluator.py ở α = 2 và α = 4 (câu trống chấm 0). Trên gpt-oss-120b, chúng tôi bổ sung nhánh đối chứng Direct AST có gợi ý quyền cho phép trên V2 nhằm tách riêng tác động của câu lệnh và kiến trúc. Tỷ lệ đảo chiều chia số lỗi lật hướng trực tiếp cho số ràng buộc nhị nguyên của từng tập (126, 65 và 40). Mọi phản hồi LLM được đệm đĩa theo mã băm SHA-256 để tái lập ngoại tuyến tất định.",
        ],
        first_indent_cm=0.4
    )

    # =========================================================================
    # 5. KẾT QUẢ THỰC NGHIỆM
    # =========================================================================
    add_section(doc, "5", "Kết quả Thực nghiệm")

    # --- 5.1 RQ1 ---
    add_subsection(doc, "5.1", "Độ trung thực Ngữ nghĩa (RQ1)")
    r1a = d120["table1_rq1_oneshot"]
    r1b = d120["table1_rq1_full"]
    r1h = d120["table1_rq1_full_by_split"]["heldout_test_stratified_15_rules"]["Overall Pipeline"]
    r1h_27 = d27["table1_rq1_full_by_split"]["heldout_test_stratified_15_rules"]["Overall Pipeline"]
    r1h_20 = d20["table1_rq1_full_by_split"]["heldout_test_stratified_15_rules"]["Overall Pipeline"]

    add_rich_paragraph(
        doc,
        [
            "Bảng 3 báo cáo độ tương đương ngữ nghĩa mức quy tắc không trọng số trên 22 quy tắc chuẩn tắc của openai/gpt-oss-120b. Ngay ở Vòng 1, biên dịch Deontic PIM đạt 0% đảo chiều, 0% crash, 0% quy tắc rỗng và 100,0% tương đương (10 trên 10) đối với nhóm thời gian và dữ liệu. Bật Thẩm định Phản thực tế và tự sửa nâng độ tương đương luồng điều khiển từ 58,33% lên 66,67% (+8,33 điểm phần trăm, sửa thành công R05 và giảm lỗi sai hoạt động từ 33,33% xuống 25,00%), đánh đổi một ca từ chối thận trọng ở Bậc 2 (R22), đồng thời mang lại lợi ích ròng lớn nhất trên bẫy Bậc 3 (+0,0514 Macro-F1 tập ẩn ở Bảng 4). Trên 11 quy tắc chuẩn tắc của tập ẩn, hệ thống đầy đủ đạt ",
            f"{r1h['Eq. (%)']:.2f}% tương đương mức quy tắc (9 trên 11, tương ứng 82,0% theo trọng số vết) với 0% đảo chiều; qwen3.8-27b và gpt-oss-20b cũng ghi nhận 0% đảo chiều cùng {r1h_27['Eq. (%)']:.2f}% và {r1h_20['Eq. (%)']:.2f}% mức quy tắc. Hiệu năng cao hơn rõ rệt trên 16 quy tắc khớp pha (81,25% tương đương quy tắc và 92,47% độ chính xác vết) so với sáu quy tắc workflow và đại diện hủy (66,67% tương đương và 79,63% độ chính xác, trong đó R05 đạt 10 trên 10 còn năm đại diện hủy đạt 60,0% tương đương và 75,00% độ chính xác), khẳng định kết quả chính không bị thổi phồng bởi nhóm proxy.",
        ],
        first_indent_cm=0.0
    )

    def fmt_rq1_row(label, m):
        str_wk = m["Strengthened (%)"] + m["Weakened (%)"]
        other = m["Abstained (%)"] + m["Crash (%)"] + m["Vacuous (%)"]
        return [label, f"{m['Eq. (%)']:.2f}", f"{str_wk:.2f}", f"{m['Reversed (%)']:.1f}", f"{m['Wrong Activity (%)']:.2f}", f"{other:.2f}"]

    add_lncs_table(
        doc,
        table_num=3,
        caption="RQ1 độ tương đương ngữ nghĩa mức quy tắc trên R01–R22 (openai/gpt-oss-120b, không trọng số). “Chặt/Lỏng” gộp Làm chặt và Làm lỏng; “Khác” gồm Từ chối, Crash và Rỗng (Crash = 0,0%, Rỗng = 0,0%). Tập ẩn gồm 11 quy tắc chuẩn tắc (4 bẫy ở Bảng 4).",
        headers=["Cấu hình / Bậc độ phức tạp", "Đúng ↑", "Chặt/Lỏng ↓", "Đảo ↓", "SaiHĐ ↓", "Khác ↓"],
        rows=[
            ["1A. Vòng 1 PIM (tắt Probing / Sửa)", "", "", "", "", ""],
            fmt_rq1_row("   Bậc 1: Luồng điều khiển (12)", r1a["Tier 1: Control-Flow Only"]),
            fmt_rq1_row("   Bậc 2: Thời gian & Dữ liệu (10)", r1a["Tier 2: Temporal & Data-Aware"]),
            fmt_rq1_row("   Tổng hợp chuẩn tắc (22)", r1a["Overall Pipeline"]),
            ["1B. Full Pipeline (Biên dịch + Probing + Sửa)", "", "", "", "", ""],
            fmt_rq1_row("   Bậc 1: Luồng điều khiển (12)", r1b["Tier 1: Control-Flow Only"]),
            fmt_rq1_row("   Bậc 2: Thời gian & Dữ liệu (10)", r1b["Tier 2: Temporal & Data-Aware"]),
            fmt_rq1_row("   Tổng hợp chuẩn tắc (22)", r1b["Overall Pipeline"]),
            fmt_rq1_row("   Tập ẩn HELDOUT_TEST (11)", r1h),
        ],
        col_widths_cm=[6.40, 1.15, 1.40, 1.05, 1.15, 1.05],
        italic_rows={0, 4},
        bold_rows={8},
        midrule_after={3},
        font_size=7.8
    )

    # --- 5.2 RQ2 ---
    add_subsection(doc, "5.2", "Triệt tiêu và Đa Mô hình (RQ2)")

    def find_row(lst, prefix):
        for r in lst:
            if r["Configuration"].startswith(prefix):
                return r
        raise KeyError(prefix)

    def find_ho(d, prefix):
        for k, v in d["table2_rq2_by_split"]["heldout_test"].items():
            if k.startswith(prefix):
                return v
        raise KeyError(prefix)

    b1_120 = find_row(d120["table2_rq2_ablation"], "Baseline 1")
    b2_120, nd_120 = [find_row(d120["table2_rq2_ablation"], p) for p in ("Baseline 2", "- Behavioral")]
    b2_120h, nd_120h = [find_ho(d120, p) for p in ("Baseline 2", "- Behavioral")]
    nbp_120 = dbpa["ablation_arms"]["- Behavioral Profile Only (Deontic PIM + CEGIS + Phi ON; B(L) OFF)"]["all_300"]
    nbp_120h = dbpa["ablation_arms"]["- Behavioral Profile Only (Deontic PIM + CEGIS + Phi ON; B(L) OFF)"]["heldout_150"]
    v2_120 = dv2["models"]["openai/gpt-oss-120b"]
    v2_27 = dv2["models"]["qwen/qwen3.8-27b"]
    v2_20 = dv2["models"]["openai/gpt-oss-20b"]
    ns_120, ns_120h = v2_120["no_repair_all_300"], v2_120["no_repair_heldout_150"]
    fl_120, fl_120h = v2_120["full_all_300"], v2_120["full_heldout_150"]
    b2_27, b2_27h = find_row(d27["table2_rq2_ablation"], "Baseline 2"), find_ho(d27, "Baseline 2")
    fl_27, fl_27h = v2_27["full_all_300"], v2_27["full_heldout_150"]
    b2_20, b2_20h = find_row(d20["table2_rq2_ablation"], "Baseline 2"), find_ho(d20, "Baseline 2")
    fl_20, fl_20h = v2_20["full_all_300"], v2_20["full_heldout_150"]

    add_rich_paragraph(
        doc,
        [
            ("Phân bổ Đóng góp Leave-One-Out. ", "b"),
            f"Bảng 4 đánh giá từng thành phần dưới hồ sơ hành vi theo ngữ nghĩa DECLARE ở chế độ cảnh báo, còn Bảng S4 Phụ lục lưu các cột độ chính xác tương ứng. Trên gpt-oss-120b, hệ thống đầy đủ đạt {fl_120h['Macro_F1']:.4f} Macro-F1 tập ẩn ({fl_120h['Strict_Accuracy (%)']:.2f}% độ chính xác tập ẩn và {fl_120['Macro_F1']:.4f} F1 chung trên 300 hồ sơ), vượt Vanilla RAG {fl_120['Macro_F1']-b1_120['Conformance_F1']:.4f} điểm và vượt One-Shot DECLARE {fl_120h['Macro_F1']-b2_120h['Macro_F1']:.4f} điểm trên các quy tắc ẩn. Bật Deontic PIM khi tắt hồ sơ hành vi nâng tỷ lệ xử lý phân giải (Hdl) từ 90,7% lên 100,0%, tăng F1 chung thêm {nbp_120['Macro_F1']-nd_120['Conformance_F1']:.4f} và tăng độ tương đương tập ẩn thêm 16 điểm phần trăm (từ 46% lên 62%). So với cấu hình đầy đủ, bỏ riêng hồ sơ hành vi làm giảm Macro-F1 tập ẩn {fl_120h['Macro_F1']-nbp_120h['Macro_F1']:.4f} điểm (giảm 20 điểm tương đương tập ẩn và 13 điểm bắt bẫy), còn tắt vòng lặp tự sửa làm giảm Macro-F1 tập ẩn {fl_120h['Macro_F1']-ns_120h['Macro_F1']:.4f} điểm và hạ tỷ lệ xử lý xuống 95,7% do 13 ca ở R26 dừng tại cảnh báo Vòng 1 chưa phân giải chứ không crash. Vì hai nhánh triệt tiêu này tắt hai công tắc khác nhau quanh hệ thống đầy đủ, các mức giảm phản ánh tương tác cộng hưởng giữa hồ sơ hành vi và vòng sửa chứ không cộng tuyến tính.",
        ],
        first_indent_cm=0.0
    )

    add_rich_paragraph(
        doc,
        [
            ("Tổng quát Đa Mô hình và Nguồn gốc Vết. ", "b"),
            f"Trên từng mô hình 20B, 27B và 120B, hệ thống đầy đủ duy trì 100,0% tỷ lệ xử lý phân giải (96,0% thực thi AST thô, tức 288 trên 300 hồ sơ mỗi mô hình, cộng 4,0% từ chối an toàn ở bẫy thiếu thuộc tính R27 và 0% crash), 100,0% phát hiện bẫy vết Φ (24 trên 24 ở R29–R30), 0% đảo chiều và mức tăng Macro-F1 tập ẩn ổn định so với One-Shot DECLARE (+{fl_20h['Macro_F1']-b2_20h['Macro_F1']:.4f} ở 20B, +{fl_27h['Macro_F1']-b2_27h['Macro_F1']:.4f} ở 27B và +{fl_120h['Macro_F1']-b2_120h['Macro_F1']:.4f} ở 120B). Trong khi 120B và 27B khớp chế độ strict dưới ghi đè cảnh báo, mô hình 20B đã tái khẳng định hoạt động sai (A_Complete) ở R03 để ghi đè cảnh báo ({fl_20h['Macro_F1']:.4f} so với 0,6509 ở chế độ strict), khẳng định thực nghiệm vì sao cơ chế ghi đè đóng vai trò giảm báo động giả hơn là kiểm chứng độc lập. Trên 120B, kết quả mạnh hơn trên 224 vết thực nguyên bản ({daud['models']['openai/gpt-oss-120b']['Real Unaltered BPIC 2017 (All)']['acc']:.2f}% độ chính xác và {daud['models']['openai/gpt-oss-120b']['Real Unaltered BPIC 2017 (All)']['macro_f1']:.4f} F1 chung; {daud['models']['openai/gpt-oss-120b']['HELDOUT Real Unaltered']['acc']:.2f}% và {daud['models']['openai/gpt-oss-120b']['HELDOUT Real Unaltered']['macro_f1']:.4f} trên 99 vết thực tập ẩn) so với 76 vết tiêm lỗi ({daud['models']['openai/gpt-oss-120b']['Controlled Fault-Injected (All)']['acc']:.2f}% và {daud['models']['openai/gpt-oss-120b']['Controlled Fault-Injected (All)']['macro_f1']:.4f} chung; {daud['models']['openai/gpt-oss-120b']['HELDOUT Fault-Injected']['acc']:.2f}% và {daud['models']['openai/gpt-oss-120b']['HELDOUT Fault-Injected']['macro_f1']:.4f} trên 51 vết tiêm lỗi tập ẩn).",
        ],
        first_indent_cm=0.4
    )

    add_lncs_table(
        doc,
        table_num=4,
        caption="RQ2 triệt tiêu leave-one-out và kết quả đa mô hình dưới B(L) theo ngữ nghĩa DECLARE. Công tắc D/B/R lần lượt là Deontic PIM, B(L) và vòng sửa lặp (≤5 vòng; ✗ = 1 lượt). Hdl = Tỷ lệ Xử lý Phân giải (n=300; Full = 96,0% thực thi AST thô + 4,0% từ chối an toàn R27, 0% crash); HO NEq (n=100); HO F1 (n=150); Trap (n=100: 76 luật/lược đồ + 24 vết Φ). Full giữ 0/22 Đảo chiều và 24/24 Trace Φ trên cả ba LLM (cột Accuracy ở Bảng S4 Phụ lục).",
        headers=["Mô hình & Cấu hình", "D/B/R", "HO NEq", "HO F1", "Hdl", "Trap", "F1(300)"],
        rows=[
            ["120B — B1: Vanilla RAG QA", "—", "—", "—", "N/A", f"{b1_120['Trap_Detection_Rate (%)']:.0f}%", f"{b1_120['Conformance_F1']:.4f}"],
            ["120B — B2: One-Shot DECLARE", "✗/✗/✗", f"{b2_120h['Normative_Eq_Rate (%)']:.0f}%", f"{b2_120h['Macro_F1']:.4f}", f"{b2_120['Executable_Rate (%)']:.1f}%", f"{b2_120['Trap_Detection_Rate (%)']:.0f}%", f"{b2_120['Conformance_F1']:.4f}"],
            ["120B — (−) Deontic & Hồ sơ", "✗/✗/✓", f"{nd_120h['Normative_Eq_Rate (%)']:.0f}%", f"{nd_120h['Macro_F1']:.4f}", f"{nd_120['Executable_Rate (%)']:.1f}%", f"{nd_120['Trap_Detection_Rate (%)']:.0f}%", f"{nd_120['Conformance_F1']:.4f}"],
            ["120B — (−) Bỏ Hồ sơ B(L) (giữ D+R)", "✓/✗/✓", f"{nbp_120h['Normative_Eq_Rate (%)']:.0f}%", f"{nbp_120h['Macro_F1']:.4f}", f"{nbp_120['Executable_Rate (%)']:.1f}%", f"{nbp_120['Trap_Detection_Rate (%)']:.0f}%", f"{nbp_120['Macro_F1']:.4f}"],
            ["120B — (−) Vòng sửa (1 lượt)", "✓/✓/✗", f"{ns_120h['Normative_Eq_Rate (%)']:.0f}%", f"{ns_120h['Macro_F1']:.4f}", f"{ns_120['Executable_Rate (%)']:.1f}%", f"{ns_120['Trap_Detection_Rate (%)']:.0f}%", f"{ns_120['Macro_F1']:.4f}"],
            ["120B — Full (Advisory Override)", "✓/✓/✓", f"{fl_120h['Normative_Eq_Rate (%)']:.0f}%", f"{fl_120h['Macro_F1']:.4f}", f"{fl_120['Executable_Rate (%)']:.1f}%", f"{fl_120['Trap_Detection_Rate (%)']:.0f}%", f"{fl_120['Macro_F1']:.4f}"],
            ["27B — B2: One-Shot DECLARE", "✗/✗/✗", f"{b2_27h['Normative_Eq_Rate (%)']:.0f}%", f"{b2_27h['Macro_F1']:.4f}", f"{b2_27['Executable_Rate (%)']:.1f}%", f"{b2_27['Trap_Detection_Rate (%)']:.0f}%", f"{b2_27['Conformance_F1']:.4f}"],
            ["27B — Full Pipeline Đề xuất", "✓/✓/✓", f"{fl_27h['Normative_Eq_Rate (%)']:.0f}%", f"{fl_27h['Macro_F1']:.4f}", f"{fl_27['Executable_Rate (%)']:.1f}%", f"{fl_27['Trap_Detection_Rate (%)']:.0f}%", f"{fl_27['Macro_F1']:.4f}"],
            ["20B — B2: One-Shot DECLARE", "✗/✗/✗", f"{b2_20h['Normative_Eq_Rate (%)']:.0f}%", f"{b2_20h['Macro_F1']:.4f}", f"{b2_20['Executable_Rate (%)']:.1f}%", f"{b2_20['Trap_Detection_Rate (%)']:.0f}%", f"{b2_20['Conformance_F1']:.4f}"],
            ["20B — Full Pipeline Đề xuất", "✓/✓/✓", f"{fl_20h['Normative_Eq_Rate (%)']:.0f}%", f"{fl_20h['Macro_F1']:.4f}", f"{fl_20['Executable_Rate (%)']:.1f}%", f"{fl_20['Trap_Detection_Rate (%)']:.0f}%", f"{fl_20['Macro_F1']:.4f}"],
        ],
        col_widths_cm=[4.85, 1.15, 1.25, 1.25, 1.25, 1.15, 1.30],
        bold_rows={5, 7, 9},
        midrule_after={5, 7},
        font_size=7.7
    )

    # --- 5.3 Audit Fidelity and Case Studies ---
    add_subsection(doc, "5.3", "Độ trung thực Bằng chứng và Ca Nghiên cứu (RQ2)")
    r3 = d120["table3_rq3_metrics"]
    ent_r = r3["ENTAILED (Tuân thủ)"]
    con_r = r3["CONTRADICTED (Vi phạm)"]
    bas_r = r3["BASELESS (Ảo giác / Thiếu bằng chứng Φ)"]
    ov_r = r3["Trung bình Toàn hệ thống (Overall)"]
    ev3 = v2_120["evidence_3way_breakdown"]

    add_rich_paragraph(
        doc,
        [
            ("Cân bằng Ba lớp, Thời gian Thực thi và Bằng chứng Liên hợp. ", "b"),
            f"Trên toàn bộ 300 hồ sơ của gpt-oss-120b có bật báo cáo kiểm toán LLM (bảng chi tiết từng lớp tại Bảng S4 Phụ lục), hiệu năng cân bằng đều giữa cả ba trạng thái: ENTAILED đạt {ent_r['F1-Score']:.4f} F1 ({ent_r['Precision']:.4f} precision và {ent_r['Recall']:.4f} recall), CONTRADICTED đạt {con_r['Precision']:.4f} precision cùng {con_r['F1-Score']:.4f} F1, còn BASELESS đạt {bas_r['F1-Score']:.4f} F1, cho F1 tổng {ov_r['F1-Score']:.4f} với trung bình {v2_120['full_all_300']['Avg_Retry_Rounds']:.2f} lượt sửa bổ sung mỗi hồ sơ. Tách riêng chi phí biên dịch quy tắc một lần (trung bình 1,07 vòng kèm giám khảo ẩn công thức), kiểm chứng tất định bằng Declare4Py chỉ tốn {ov_r['Avg_Verification_Time (s)']*1000:.1f} ms mỗi vết trên một tiến trình CPU Intel. Do chứng minh tượng trưng tất định suy ra đúng nhãn Declare4Py, ba tiêu chí kiểm toán tạo thành cấu trúc bao hàm chặt—239 chứng minh tượng trưng trung thực nằm trong 265 nhãn khớp chính xác nằm trong 300 báo cáo đạt hậu kiểm trích dẫn—đạt 100,0% hậu kiểm trích dẫn và {ev3['overall']['joint_3way_pct']:.2f}% Độ trung thực Bằng chứng Kiểm toán Liên hợp (76,0% trên ENTAILED, 76,0% trên CONTRADICTED và 87,0% trên BASELESS, cùng 26 ca khớp nhãn tình cờ dưới lỗi sai hoạt động và 35 ca sai nhãn).",
        ],
        first_indent_cm=0.0
    )

    add_rich_paragraph(
        doc,
        [
            ("Ca nghiên cứu Định tính. ", "b"),
            "Nhật ký thực thi minh họa cách từng giai đoạn phát huy tác dụng trên các quy tắc thực tế. Ở Điều 8(1) R17 trên mô hình 120B, Deontic PIM biên dịch trực tiếp nghĩa vụ thẩm định tín dụng kèm điều kiện CreditScore > 0 thành ràng buộc Precedence trước khi phê duyệt hồ sơ ngay Vòng 1. Ở Điều 5(1) R05, Thẩm định Phản thực tế phát hiện nhầm lẫn giữa bước tạo đề nghị và bước lưu đề nghị qua đột biến thiếu phản hồi rồi sửa đúng ở Vòng 2. Ở Điều 9(2) R26 trên cả ba mô hình, tỷ lệ hỗ trợ phản hồi mức sự kiện từ từ chối hồ sơ sang tạo đề nghị bằng 0,0000 trên 3.753 lần từ chối, lập tức cảnh báo quy tắc ảo giác; kể cả khi 27B kích hoạt ghi đè cảnh báo, Giai đoạn 3 vẫn bác bỏ R26 về BASELESS.",
        ],
        first_indent_cm=0.4
    )

    # --- 5.4 RQ3 External ---
    add_subsection(doc, "5.4", "Tổng quát hóa Đa miền (RQ3)")

    t_fs = dt2d["official_baselines"]["Few-Shot (Gemma-7b, DSS 2026)"]
    t_cot = dt2d["official_baselines"]["Few-Shot CoT (Gemma-7b-it, DSS 2026)"]
    t_ft = dt2d["official_baselines"]["Fine-tuned LLM (Gemma-7b, DSS 2026 — Supervised)"]
    t_dir = dt2d["evaluated_systems"]["Direct AST One-Shot (openai/gpt-oss-120b)"]
    t_deo = dt2d["evaluated_systems"]["Deontic PIM Compiler (openai/gpt-oss-120b, Zero-FT)"]
    t_cf = dt2d["evaluated_systems"]["Deontic PIM + Counterfactual Probing (openai/gpt-oss-120b, Zero-FT)"]

    v1s = dv12["splits"]["V1"]
    v2s = dv12["splits"]["V2"]
    v1_ft = v1s["park_dss_2026_finetuned_gemma7b"]
    v1_dir = v1s["evaluated_systems"]["Direct AST One-Shot (openai/gpt-oss-120b)"]
    v1_deo = v1s["evaluated_systems"]["Deontic PIM Compiler (openai/gpt-oss-120b, Zero-FT)"]
    v1_cf = v1s["evaluated_systems"]["Deontic PIM + Counterfactual Probing (openai/gpt-oss-120b, Zero-FT)"]
    v2_ft = v2s["park_dss_2026_finetuned_gemma7b"]
    v2_dir = v2s["evaluated_systems"]["Direct AST One-Shot (openai/gpt-oss-120b)"]
    v2_ph = v2s["evaluated_systems"]["Direct AST + Permission Hint (openai/gpt-oss-120b, Control)"]
    v2_deo = v2s["evaluated_systems"]["Deontic PIM Compiler (openai/gpt-oss-120b, Zero-FT)"]
    v2_cf = v2s["evaluated_systems"]["Deontic PIM + Counterfactual Probing (openai/gpt-oss-120b, Zero-FT)"]

    add_rich_paragraph(
        doc,
        [
            "Như phép kiểm thử năng lực biểu đạt tách biệt khỏi trích xuất LLM thực tế, biên dịch trực tiếp các Deontic PIM chuẩn sang DECLARE đạt 100,0% độ đúng mẫu trên cả ba tập (170, 80 và 45 câu), với sai lệch nhỏ ở F1", ("α=2", "sub"),
            " mức ký tự (0,9985 trên Text2Declare và 0,9833 trên V2) hoàn toàn do bốn khác biệt dấu câu trong tệp CSV gốc. Bảng 5 tổng hợp kết quả LLM thực tế trên ba bộ chuẩn ngoài miền:",
        ],
        first_indent_cm=0.0
    )

    ext_bullets = [
        ("Text2Declare (170 câu, 126 ràng buộc nhị nguyên). ",
         f"Với 0 giờ tinh chỉnh GPU và một lượt gọi LLM mỗi câu, Deontic PIM đạt {t_deo['template_accuracy_pct']:.2f}% độ đúng mẫu (146 trên 170, F1(α=2) = {t_deo['f1_a2']:.4f}), vượt Few-Shot CoT {t_deo['template_accuracy_pct']-t_cot['template_accuracy_pct']:.2f} điểm phần trăm với 0% đảo chiều. Các câu tổng hợp RespondedExistence chiếm 16 trên 24 lỗi (66,7%); trên 10 mẫu còn lại (152 câu), Deontic PIM đạt 94,74% không cần tinh chỉnh, gồm 100,0% ở Precedence và 100,0% ở Response khi bật thẩm định phản thực tế."),
        ("Tập Ngoại vi V1 (80 câu, 65 ràng buộc nhị nguyên). ",
         f"Deontic PIM đạt {v1_deo['template_accuracy_pct']:.2f}% độ đúng mẫu, vượt van der Aa và cộng sự {cite('vanderaa2019extracting')} {v1_deo['template_accuracy_pct']-53.80:.2f} điểm và vượt Direct AST {v1_deo['template_accuracy_pct']-v1_dir['template_accuracy_pct']:.2f} điểm với 0% đảo chiều (so với {v1_dir['reversed_direction_pct']:.2f}%, tức 3 trên 65, của Direct AST)."),
        ("Tập Ngoại vi V2 (45 câu, 40 ràng buộc nhị nguyên) và Tách Biến Nhiễu. ",
         f"Trên V2 giàu quyền cho phép, Direct AST giảm xuống {v2_dir['template_accuracy_pct']:.2f}% với {v2_dir['reversed_direction_pct']:.2f}% đảo chiều (3 trên 40). Thêm gợi ý quyền cho phép trên cùng mô hình 120B nâng độ đúng thêm 15,56 điểm lên {v2_ph['template_accuracy_pct']:.2f}% và xóa lỗi đảo chiều, nhưng Response vẫn dừng ở 71,43% (10 trên 14). Chuyển sang Deontic PIM tạo thêm +6,67 điểm phần trăm lợi ích kiến trúc thuần túy, đạt {v2_deo['template_accuracy_pct']:.2f}% độ đúng mẫu (44 trên 45, F1(α=2) = {v2_deo['f1_a2']:.4f}, 100,0% ở Response và 0% đảo chiều)—nhỉnh hơn một câu so với Gemma-7b tinh chỉnh ({v2_ft['template_accuracy_pct']:.2f}%) như mốc tham khảo khác quy mô."),
    ]
    for pref, txt in ext_bullets:
        add_rich_paragraph(doc, [("• " + pref, "b"), txt], left_indent_cm=0.30, space_after=1.2)

    add_lncs_table(
        doc,
        table_num=5,
        caption="RQ3 đánh giá trên các bộ chuẩn công khai Text2Declare (170; n=126 nhị nguyên), V1 (80; n=65 nhị nguyên) và V2 (45; n=40 nhị nguyên) qua constraint_evaluator.py nguyên bản (11 mẫu từ vựng mở; F1(α=4) tại Bảng S4 Phụ lục). Mẫu số cột Đảo là số ràng buộc nhị nguyên của từng tập (126 / 65 / 40).",
        headers=["Tập", "Phương pháp / Công trình (Chế độ)", "Đúng Mẫu ↑", "F1(α=2) ↑", "Đảo ↓", "Lượt"],
        rows=[
            ["T2D (170)", f"Few-Shot Gemma-7b {cite('park2026text2declare')} (0-FT)", f"{t_fs['template_accuracy_pct']:.2f}%", f"{t_fs['f1_a2']:.4f}", f"{t_fs['reversed_direction_pct']:.2f}%", "—"],
            ["T2D (170)", f"Few-Shot CoT Gemma-7b-it {cite('park2026text2declare')} (0-FT)", f"{t_cot['template_accuracy_pct']:.2f}%", f"{t_cot['f1_a2']:.4f}", f"{t_cot['reversed_direction_pct']:.2f}%", "—"],
            ["T2D (170)", f"Fine-tuned Gemma-7b {cite('park2026text2declare')} (LoRA ≥16G)", f"{t_ft['template_accuracy_pct']:.2f}%", f"{t_ft['f1_a2']:.4f}", f"{t_ft['reversed_direction_pct']:.2f}%", "—"],
            ["T2D (170)", "Direct AST One-Shot (120B, 0-FT)", f"{t_dir['template_accuracy_pct']:.2f}%", f"{t_dir['f1_a2']:.4f}", f"{t_dir['reversed_direction_pct']:.2f}%", f"{t_dir['avg_llm_calls']:.2f}"],
            ["T2D (170)", "Deontic PIM Compiler (120B, 0-FT)", f"{t_deo['template_accuracy_pct']:.2f}%", f"{t_deo['f1_a2']:.4f}", f"{t_deo['reversed_direction_pct']:.2f}%", f"{t_deo['avg_llm_calls']:.2f}"],
            ["T2D (170)", "Deontic PIM + Counterfactual (120B, 0-FT)", f"{t_cf['template_accuracy_pct']:.2f}%", f"{t_cf['f1_a2']:.4f}", f"{t_cf['reversed_direction_pct']:.2f}%", f"{t_cf['avg_llm_calls']:.2f}"],
            ["V1 (80)", f"van der Aa et al. {cite('vanderaa2019extracting')} (Rule NLP)", "53.80%", "—", "—", "—"],
            ["V1 (80)", f"Fine-tuned Gemma-7b {cite('park2026text2declare')} (LoRA ≥16G)", f"{v1_ft['template_accuracy_pct']:.2f}%", f"{v1_ft['f1_a2']:.4f}", f"{v1_ft['reversed_direction_pct']:.2f}%", "—"],
            ["V1 (80)", "Direct AST One-Shot (120B, 0-FT)", f"{v1_dir['template_accuracy_pct']:.2f}%", f"{v1_dir['f1_a2']:.4f}", f"{v1_dir['reversed_direction_pct']:.2f}%", f"{v1_dir['avg_llm_calls']:.2f}"],
            ["V1 (80)", "Deontic PIM Compiler (120B, 0-FT)", f"{v1_deo['template_accuracy_pct']:.2f}%", f"{v1_deo['f1_a2']:.4f}", f"{v1_deo['reversed_direction_pct']:.2f}%", f"{v1_deo['avg_llm_calls']:.2f}"],
            ["V1 (80)", "Deontic PIM + Counterfactual (120B, 0-FT)", f"{v1_cf['template_accuracy_pct']:.2f}%", f"{v1_cf['f1_a2']:.4f}", f"{v1_cf['reversed_direction_pct']:.2f}%", f"{v1_cf['avg_llm_calls']:.2f}"],
            ["V2 (45)", f"van der Aa et al. {cite('vanderaa2019extracting')} (Rule NLP)", "82.20%", "—", "—", "—"],
            ["V2 (45)", f"Fine-tuned Gemma-7b {cite('park2026text2declare')} (LoRA ≥16G)", f"{v2_ft['template_accuracy_pct']:.2f}%", f"{v2_ft['f1_a2']:.4f}", f"{v2_ft['reversed_direction_pct']:.2f}%", "—"],
            ["V2 (45)", "Direct AST One-Shot (120B, 0-FT)", f"{v2_dir['template_accuracy_pct']:.2f}%", f"{v2_dir['f1_a2']:.4f}", f"{v2_dir['reversed_direction_pct']:.2f}%", f"{v2_dir['avg_llm_calls']:.2f}"],
            ["V2 (45)", "Direct AST + Perm. Hint (120B, Ctrl)", f"{v2_ph['template_accuracy_pct']:.2f}%", f"{v2_ph['f1_a2']:.4f}", f"{v2_ph['reversed_direction_pct']:.2f}%", f"{v2_ph['avg_llm_calls']:.2f}"],
            ["V2 (45)", "Deontic PIM Compiler (120B, 0-FT)", f"{v2_deo['template_accuracy_pct']:.2f}%", f"{v2_deo['f1_a2']:.4f}", f"{v2_deo['reversed_direction_pct']:.2f}%", f"{v2_deo['avg_llm_calls']:.2f}"],
            ["V2 (45)", "Deontic PIM + Counterfactual (120B, 0-FT)", f"{v2_cf['template_accuracy_pct']:.2f}%", f"{v2_cf['f1_a2']:.4f}", f"{v2_cf['reversed_direction_pct']:.2f}%", f"{v2_cf['avg_llm_calls']:.2f}"],
        ],
        col_widths_cm=[1.50, 5.75, 1.35, 1.40, 1.15, 1.05],
        left_cols={0, 1},
        bold_rows={4, 9, 15},
        midrule_after={5, 10},
        font_size=7.7
    )

    # =========================================================================
    # 6. THẢO LUẬN
    # =========================================================================
    add_section(doc, "6", "Thảo luận")

    add_subsection(doc, "6.1", "Ranh giới Chi phí – Lợi ích")
    add_rich_paragraph(
        doc,
        [
            "Đối chiếu Nhánh 1 và Nhánh 2 phác họa ranh giới ứng dụng rõ rệt. Với dịch câu đơn sạch không bẫy (Text2Declare, V1, V2), biên dịch Deontic PIM đơn lượt (1,0 lượt gọi, 0h GPU) đạt đánh đổi chi phí – độ chính xác tốt nhất với 0,00% đảo chiều trên cả 231 ràng buộc nhị nguyên, còn Thẩm định Phản thực tế (2,01–2,18 lượt) tăng độ trễ mà không giải quyết quy ước đặc thù (RespondedExistence) và có thể phê phán quá chặt câu biên (1 câu từ chối ở V2). Ngược lại, trên kiểm toán nhật ký thực chứa miễn trừ, ngưỡng số và sai lệch lược đồ (BPIC 2017), Thẩm định Phản thực tế và vòng lặp tự sửa đóng vai trò thiết yếu—nâng Macro-F1 tập ẩn thêm +0,0514 và Bậc 1 thêm +8,33 đpt—còn chốt Φ thực thi từ chối vết tất định (24/24). Do đó, người vận hành có thể dùng riêng trình biên dịch để soạn thảo nhanh và bật đầy đủ vòng lặp khi kiểm toán thực tế.",
        ],
        first_indent_cm=0.0
    )

    add_subsection(doc, "6.2", "Hạn chế và Tính hợp lệ")
    add_rich_paragraph(
        doc,
        [
            ("Phạm vi Pháp lý và Nhật ký. ", "b"),
            "Nhật ký sự kiện chỉ ghi chuyển tiếp CNTT cấp hồ sơ ứng dụng mà không lưu thực chất pháp lý hay tương quan đối tượng OfferID liên sự kiện. Vì 27,16% hồ sơ BPIC 2017 chứa nhiều OfferID, các cặp hoạt động đề nghị như R05 và R07 chỉ đóng vai trò chỉ báo thứ tự cấp hồ sơ chứ không kiểm tra vòng đời từng đề nghị độc lập. Ba mươi quy tắc vàng do tác giả biên soạn chưa qua thẩm định chuyên gia luật độc lập, còn Chỉ thị 2008/48/EC là mốc lịch sử cấp EU chứ không thay thế luật chuyển hóa Hà Lan hay Chỉ thị (EU) 2023/2225 ", cite("eu2023directive"), ".",
        ],
        first_indent_cm=0.0
    )

    add_rich_paragraph(
        doc,
        [
            ("Tính hợp lệ Mô hình và Thực nghiệm. ", "b"),
            "Thời hạn được tính theo ngày 24 giờ UTC liên tục thay vì ngày lịch theo múi giờ, và B(L) là bộ lọc mức hoạt động không hạn giờ giao phần kiểm chứng chính xác điều kiện dữ liệu và hạn ngày cho Declare4Py. Chốt số dựa vào thẩm định phản thực tế để phân giải điều khoản đa ngưỡng cùng đơn vị và miễn trừ CreditScore = 0 thuần túy theo quy ước log BPIC 2017; triệt tiêu riêng Chốt Hậu kiểm Trích dẫn và chốt Φ mức vết để cho nghiên cứu sau. Cuối cùng, phân bổ cân bằng 50–50–50 và 25,3% tiêm lỗi phục vụ đánh giá có kiểm soát thay vì phản ánh tỷ lệ vi phạm ngân hàng thực; giám khảo ẩn công thức dùng chung mô hình nền với bộ sinh khiến ghi đè cảnh báo chỉ giảm báo động giả; và Deontic PIM nguyên tử chưa mô hình hóa điều luật nhiều ngoại lệ lồng nhau.",
        ],
        first_indent_cm=0.4
    )

    add_rich_paragraph(
        doc,
        [
            ("Tính hợp lệ Ngoại tại và Khả năng Tái lập. ", "b"),
            "Đặt gpt-oss-120b (Zero-FT) cạnh Gemma-7b tinh chỉnh ", cite("park2026text2declare"),
            " khác quy mô tham số và chế độ huấn luyện; kết luận nhân quả chỉ neo chặt trong đối chứng cùng mô hình 120B. Kiểm toán luật–nhật ký đầu–cuối hiện đánh giá trên tín dụng tiêu dùng và cần mở rộng sang y tế, hành chính công. Hai lỗi còn tồn tại là chọn nhầm hoạt động cận kề vòng đời (13,64%–22,73% trên BPIC 2017) và câu tổng hợp RespondedExistence (16/18 trên Text2Declare). Bảng ánh xạ đầy đủ (appendix_rules_R01_R30.csv) và các bảng kiểm toán bổ sung (appendix_supplementary_tables.md) được đính kèm dưới dạng Tài liệu Bổ sung ẩn danh cùng mã nguồn, prompt, 77 kiểm thử tự động và đệm SHA-256 cho tái lập --cache-only tất định.",
        ],
        first_indent_cm=0.4
    )

    # =========================================================================
    # 7. KẾT LUẬN
    # =========================================================================
    add_section(doc, "7", "Kết luận")

    add_rich_paragraph(
        doc,
        [
            "Chúng tôi đã đề xuất khung Tượng trưng – Nơ-ron Deontic Hướng Hành vi kết hợp Hồ sơ Hành vi không hạn giờ theo ngữ nghĩa DECLARE dưới cơ chế Cảnh báo Ưu tiên Nguồn Chuẩn tắc, trình biên dịch Deontic PIM tất định, thẩm định phản thực tế kèm vòng lặp tự sửa lấy cảm hứng từ CEGIS và chốt an toàn tri thức 3 trạng thái khớp vai trò kích hoạt (Φ). Trên Chỉ thị 2008/48/EC + BPIC 2017 (31.411 hồ sơ đã hoàn tất; ba LLM 20B–120B), hệ thống đạt 100,0% xử lý phân giải (0% crash), 100,0% phát hiện bẫy vết Φ, 0,0% đảo chiều, kiểm chứng tượng trưng 4,2 ms/vết, 79,67% Độ trung thực Bằng chứng Liên hợp (100% hậu kiểm trích dẫn) và Macro-F1 tập ẩn 0,8391 (0,8716 trên vết thực nguyên bản; 92,47% độ chính xác trên quy tắc khớp pha). Trên các bộ chuẩn công khai (Text2Declare, V1, V2), Deontic PIM đạt 0,0% đảo chiều (0/231 ràng buộc nhị nguyên) và +6,67 đpt lợi ích kiến trúc thuần túy trên V2 (97,78%).",
        ],
        first_indent_cm=0.0
    )

    add_rich_paragraph(
        doc,
        [
            "Hướng phát triển tương lai gồm: (i) kiểm tra DECLARE hướng đối tượng có tương quan OfferID và phân rã pha vòng đời hai bước, (ii) mở rộng Deontic PIM tổ hợp đa mệnh đề kèm ngữ nghĩa ngày lịch theo múi giờ và giám khảo độc lập khác họ mô hình hoặc chuyên gia pháp lý, (iii) đánh giá trên nhật ký y tế và hành chính công theo Chỉ thị (EU) 2023/2225 ", cite("eu2023directive"),
            ", và (iv) kết nối vòng lặp sửa quy tắc với sửa mô hình quy trình hạ nguồn ", cite("loebbecke2026pcvera"), " cho quản trị tuân thủ khép kín.",
        ],
        first_indent_cm=0.4
    )

    # =========================================================================
    # TÀI LIỆU THAM KHẢO (Giữ nguyên chuẩn học thuật quốc tế splncs04)
    # =========================================================================
    add_section(doc, "", "Tài liệu Tham khảo")
    doc.paragraphs[-1].runs[0].text = "Tài liệu Tham khảo"

    for idx, (key, ref_text) in enumerate(REFERENCES, 1):
        p = doc.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
        pf = p.paragraph_format
        pf.left_indent = Cm(0.65)
        pf.first_line_indent = Cm(-0.65)
        pf.space_before = Pt(0)
        pf.space_after = Pt(0.5)
        pf.line_spacing = 0.90
        add_run_styled(p, f"{idx}.\t{ref_text}", size=8.0)

    uncited = set(REF_INDEX.keys()) - CITED_VI
    assert not uncited, f"Uncited references in VI paper: {uncited}"

    out_path = OUT_DOCX_VI
    try:
        doc.save(str(out_path))
    except PermissionError:
        out_path = PAPER_DIR / "Springer_LNCS_Paper_VI_v2.docx"
        doc.save(str(out_path))
    print(f"Saved Vietnamese Springer LNCS Word paper: {out_path}")
    print(f"Verified 100% citation coverage: {len(CITED_VI)}/{len(REFERENCES)} references cited.")


if __name__ == "__main__":
    build_springer_lncs_docx_vi()
