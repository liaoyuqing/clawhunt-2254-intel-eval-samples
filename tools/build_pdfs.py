# -*- coding: utf-8 -*-
"""生成 6 个 PDF 附件：4 个文本型、1 个扫描件（无文本层）、1 个加密件。

用法：python tools/build_pdfs.py [--out <仓库根目录>]
依赖：reportlab（文本型）、Pillow（扫描件位图）、pypdf（加密）。
"""
import os, sys, argparse, io

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from data_edge import ATTACHMENTS, FAKE_COMPANIES
import pdf_secret
import pdf_sample

from reportlab.lib.pagesizes import A4
from reportlab.lib.units import mm
from reportlab.pdfgen import canvas
from reportlab.lib.utils import ImageReader
from PIL import Image, ImageDraw, ImageFont

NL = chr(10)

CJK_FONT_CANDIDATES = [
    "C:/Windows/Fonts/msyh.ttc",
    "C:/Windows/Fonts/simhei.ttf",
    "C:/Windows/Fonts/simsun.ttc",
    "C:/Windows/Fonts/Deng.ttf",
]


def find_cjk_font():
    for p in CJK_FONT_CANDIDATES:
        if os.path.isfile(p):
            return p
    return None


def register_cjk():
    """注册中文字体到 reportlab，返回字体名；找不到字体时返回 None。"""
    path = find_cjk_font()
    if not path:
        return None
    try:
        from reportlab.pdfbase import pdfmetrics
        from reportlab.pdfbase.ttfonts import TTFont
        if path.lower().endswith(".ttc"):
            pdfmetrics.registerFont(TTFont("CJK", path, subfontIndex=0))
        else:
            pdfmetrics.registerFont(TTFont("CJK", path))
        return "CJK"
    except Exception as exc:  # pragma: no cover - 环境缺字体时退化为 ASCII
        print("WARN: CJK font registration failed: %s" % exc)
        return None


def _wrap(text, width):
    """按字符宽度折行（中文逐字折行）。"""
    lines, cur = [], ""
    for ch in text:
        if ch == NL:
            lines.append(cur)
            cur = ""
            continue
        cur += ch
        if len(cur) >= width:
            lines.append(cur)
            cur = ""
    if cur:
        lines.append(cur)
    return lines


def make_text_pdf(path, title, paragraphs, footer):
    font = register_cjk()
    fname = font if font else "Helvetica"
    c = canvas.Canvas(path, pagesize=A4)
    width, height = A4
    margin = 20 * mm
    usable = int((width - 2 * margin) / (4.2 * mm if font else 1.9 * mm))
    y = height - margin
    c.setFont(fname, 16)
    c.drawString(margin, y, title)
    y -= 12 * mm
    c.setFont(fname, 10.5)
    for para in paragraphs:
        for line in _wrap(para, usable):
            if y < margin + 14 * mm:
                c.setFont(fname, 8)
                c.drawString(margin, margin + 6 * mm, footer)
                c.showPage()
                y = height - margin
                c.setFont(fname, 10.5)
            c.drawString(margin, y, line)
            y -= 6 * mm
        y -= 3 * mm
    c.setFont(fname, 8)
    c.drawString(margin, margin + 6 * mm, footer)
    c.showPage()
    c.save()
    return path


def make_scanned_pdf(path, title, rows, footer):
    """扫描件：整页位图，无文本层。"""
    width, height = A4
    dpi = 150
    px_w = int(width / 72.0 * dpi)
    px_h = int(height / 72.0 * dpi)
    img = Image.new("RGB", (px_w, px_h), "white")
    d = ImageDraw.Draw(img)
    font = None
    for cand in ("C:/Windows/Fonts/msyh.ttc", "C:/Windows/Fonts/simhei.ttf"):
        if os.path.isfile(cand):
            try:
                font = ImageFont.truetype(cand, 34)
                small = ImageFont.truetype(cand, 26)
                break
            except Exception:
                font = None
    if font is None:
        font = ImageFont.load_default()
        small = font
    W, H = img.size
    d.rectangle([40, 40, W - 40, H - 40], outline="black", width=3)
    d.text((80, 90), title, fill="black", font=font)
    y = 190
    for r in rows:
        d.text((90, y), r, fill="black", font=small)
        y += 46
    d.text((90, H - 140), footer, fill="black", font=small)
    # 轻微噪点，模拟扫描质感
    import random
    rnd = random.Random(20261201)
    for _ in range(2400):
        x = rnd.randrange(40, W - 40)
        yy = rnd.randrange(40, H - 40)
        d.point((x, yy), fill=(rnd.randrange(200, 256),) * 3)
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    buf.seek(0)
    c = canvas.Canvas(path, pagesize=A4)
    c.drawImage(ImageReader(buf), 0, 0, width=width, height=height)
    c.showPage()
    c.save()
    return path


def make_encrypted_pdf(path, title, paragraphs, footer, password):
    """加密件：先生成文本型 PDF，再用 pypdf 加密。"""
    tmp = path + ".plain.pdf"
    make_text_pdf(tmp, title, paragraphs, footer)
    from pypdf import PdfReader, PdfWriter
    reader = PdfReader(tmp)
    writer = PdfWriter()
    for page in reader.pages:
        writer.add_page(page)
    writer.encrypt(password, algorithm="AES-256")
    with open(path, "wb") as f:
        writer.write(f)
    os.remove(tmp)
    return path


def build(out_root):
    att_dir = os.path.join(out_root, "data", "attachments")
    os.makedirs(att_dir, exist_ok=True)
    built = []
    skipped_unset = []
    for at in ATTACHMENTS:
        path = os.path.join(att_dir, at["file"])
        title = at["title"]
        if at["kind"] == "scanned":
            rows = []
            for i, name in enumerate(FAKE_COMPANIES[:18], 1):
                rows.append("%02d  %s" % (i, name))
            make_scanned_pdf(path, title + "（扫描件）", rows,
                             "本页为扫描图像，无文本层；企业名称均为虚构测试数据。")
        elif at["kind"] == "encrypted":
            # 口令只从环境变量读取，仓库内不保存任何口令字面量。
            if pdf_secret.is_set():
                password = pdf_secret.password()
                make_encrypted_pdf(
                    path, title,
                    pdf_sample.ENCRYPTED_SAMPLE_PARAS,
                    pdf_sample.ENCRYPTED_SAMPLE_FOOTER, password)
            else:
                # 未设置口令时保留仓库内既有的加密件：不覆盖、不猜测、不写入口令字面量。
                if not os.path.exists(path):
                    raise pdf_secret.MissingPasswordError(pdf_secret.missing_reason())
                skipped_unset.append(at["id"])
                continue
        else:
            paras = {
                "pdf-01": ["一、申报单位基本情况", "单位名称：____________________（虚构填报示例）",
                        "统一社会信用代码：____________________", "申报年度：2026 年度",
                        "二、支出明细", "项目名称 / 合同金额 / 已支付金额 / 申请金额（逐项填写）",
                        "三、声明", "本表所填内容均为示例数据，评测用途。"],
                "pdf-02": ["一、申报流程", "第 1 步：在线下载并填写申报表；第 2 步：上传证明材料；",
                        "第 3 步：主管部门形式审查；第 4 步：专家评审；第 5 步：公示与拨付。",
                        "二、材料清单", "营业执照副本复印件、鉴定证明、应用案例说明、审计报告摘要。",
                        "三、说明", "本指南为虚构评测样例。"],
                "pdf-03": ["本汇编收录甲市装备制造行业数字化改造二期项目签约信息，共 14 个项目。",
                        "项目序号 / 企业名称 / 改造方向 / 投资额（万元）",
                        "01 甲市启源精密机械有限公司 生产排程 6800",
                        "02 甲市弘毅新材料科技有限公司 质量追溯 5200",
                        "03 甲市云川数字装备有限公司 生产排程 7400",
                        "04 甲市恒远电气有限公司 仓储调度 6100",
                        "05 甲市松泽生物医药有限公司 质量追溯 4300",
                        "以上企业名称与金额均为虚构测试数据。"],
                "pdf-04": ["公示名单（共 42 家，企业名称与统一社会信用代码均为虚构）",
                        "序号 / 企业名称 / 统一社会信用代码（虚构）",
                        "01 甲市启源精密机械有限公司 / 91610000MA0000000X",
                        "02 甲市弘毅新材料科技有限公司 / 91610000MA0000001X",
                        "03 甲市云川数字装备有限公司 / 91610000MA0000002X",
                        "04 甲市恒远电气有限公司 / 91610000MA0000003X",
                        "05 甲市松泽生物医药有限公司 / 91610000MA0000004X",
                        "公示期为 7 日，异议反馈方式见正文。"],
            }[at["id"]]
            make_text_pdf(path, title, paras, "虚构评测附件 · 文本型 · 内容均为虚构")
        built.append((at["id"], at["file"], at["kind"], os.path.getsize(path)))
    return built, skipped_unset


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    args = ap.parse_args()
    out_root = os.path.abspath(args.out)
    try:
        built, skipped_unset = build(out_root)
    except pdf_secret.MissingPasswordError as exc:
        print("build_pdfs=FAIL")
        print("reason=%s" % exc)
        print("hint=set the PDF_DECRYPT_PASSWORD environment variable before rebuilding the encrypted sample")
        return 1
    print("pdfs=%d" % len(built))
    for pid, fn, kind, size in built:
        print("  %s %s kind=%s bytes=%d" % (pid, fn, kind, size))
    print("pdf_password_source=%s" % pdf_secret.source_label())
    if skipped_unset:
        print("encrypted_password_unset=%d" % len(skipped_unset))
        print("encrypted_rebuilt=no (kept the committed sample; set PDF_DECRYPT_PASSWORD to rebuild it)")
        for pid in skipped_unset:
            print("  encrypted_unset %s" % pid)
    return 0

if __name__ == "__main__":
    sys.exit(main())
