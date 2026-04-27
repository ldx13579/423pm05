import os
import hashlib
import uuid
from datetime import datetime
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import mm
from reportlab.lib import colors
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Image, Table, TableStyle
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.enums import TA_CENTER, TA_LEFT
import qrcode
from io import BytesIO
from models import Certificate, Registration, Competition
from config import Config

def generate_certificate_number(competition_id, registration_id):
    now = datetime.now()
    year = now.strftime('%Y')
    month = now.strftime('%m')
    
    unique_id = hashlib.md5(f"{competition_id}{registration_id}{uuid.uuid4()}".encode()).hexdigest()[:8].upper()
    
    return f"CERT{year}{month}{unique_id}"

def generate_security_code():
    return hashlib.sha256(uuid.uuid4().bytes).hexdigest()[:16].upper()

def generate_qr_code(data, size=150):
    qr = qrcode.QRCode(
        version=1,
        error_correction=qrcode.constants.ERROR_CORRECT_H,
        box_size=10,
        border=4,
    )
    qr.add_data(data)
    qr.make(fit=True)
    
    img = qr.make_image(fill_color="black", back_color="white")
    
    buffer = BytesIO()
    img.save(buffer, format='PNG')
    buffer.seek(0)
    
    return buffer

def add_outer_border(canvas, doc):
    page_width, page_height = A4
    
    canvas.saveState()
    
    canvas.setStrokeColor(colors.HexColor('#8B4513'))
    canvas.setLineWidth(3)
    canvas.rect(
        15*mm, 15*mm,
        page_width - 30*mm, page_height - 30*mm
    )
    
    canvas.setStrokeColor(colors.HexColor('#D4AF37'))
    canvas.setLineWidth(1)
    canvas.rect(
        18*mm, 18*mm,
        page_width - 36*mm, page_height - 36*mm
    )
    
    canvas.setStrokeColor(colors.HexColor('#F0E68C'))
    canvas.setLineWidth(0.5)
    canvas.rect(
        20*mm, 20*mm,
        page_width - 40*mm, page_height - 40*mm
    )
    
    draw_corner_ornaments(canvas, page_width, page_height)
    
    canvas.restoreState()

def draw_corner_ornaments(canvas, page_width, page_height):
    canvas.setStrokeColor(colors.HexColor('#D4AF37'))
    canvas.setLineWidth(1.5)
    
    draw_ornament(canvas, 20*mm, page_height - 20*mm, 'tl')
    draw_ornament(canvas, page_width - 20*mm, page_height - 20*mm, 'tr')
    draw_ornament(canvas, 20*mm, 20*mm, 'bl')
    draw_ornament(canvas, page_width - 20*mm, 20*mm, 'br')

def draw_ornament(canvas, x, y, position):
    size = 15*mm
    canvas.setFillColor(colors.HexColor('#D4AF37'))
    
    if position == 'tl':
        canvas.line(x, y, x + size/3, y)
        canvas.line(x, y, x, y - size/3)
        canvas.circle(x + size/6, y - size/6, 2*mm, fill=1)
    elif position == 'tr':
        canvas.line(x, y, x - size/3, y)
        canvas.line(x, y, x, y - size/3)
        canvas.circle(x - size/6, y - size/6, 2*mm, fill=1)
    elif position == 'bl':
        canvas.line(x, y, x + size/3, y)
        canvas.line(x, y, x, y + size/3)
        canvas.circle(x + size/6, y + size/6, 2*mm, fill=1)
    elif position == 'br':
        canvas.line(x, y, x - size/3, y)
        canvas.line(x, y, x, y + size/3)
        canvas.circle(x - size/6, y + size/6, 2*mm, fill=1)

def generate_certificate_pdf(registration):
    if not registration.award:
        return None
    
    competition = registration.competition
    user = registration.user
    
    certificate_number = generate_certificate_number(competition.id, registration.id)
    security_code = generate_security_code()
    
    cert_dir = os.path.join(Config.CERTIFICATE_FOLDER, str(competition.id))
    os.makedirs(cert_dir, exist_ok=True)
    
    qr_dir = os.path.join(Config.CERTIFICATE_FOLDER, 'qr_codes')
    os.makedirs(qr_dir, exist_ok=True)
    
    verify_url = f"http://localhost:5000/certificate/verify/{security_code}"
    qr_buffer = generate_qr_code(verify_url)
    qr_filename = f"{certificate_number}_qr.png"
    qr_path = os.path.join(qr_dir, qr_filename)
    
    with open(qr_path, 'wb') as f:
        f.write(qr_buffer.getvalue())
    
    pdf_filename = f"{certificate_number}.pdf"
    pdf_path = os.path.join(cert_dir, pdf_filename)
    
    doc = SimpleDocTemplate(
        pdf_path,
        pagesize=A4,
        rightMargin=20*mm,
        leftMargin=20*mm,
        topMargin=20*mm,
        bottomMargin=20*mm
    )
    
    styles = getSampleStyleSheet()
    
    title_style = ParagraphStyle(
        'CertificateTitle',
        parent=styles['Title'],
        fontSize=32,
        spaceAfter=20,
        alignment=TA_CENTER,
        textColor=colors.HexColor('#1a5276')
    )
    
    subtitle_style = ParagraphStyle(
        'CertificateSubtitle',
        parent=styles['Normal'],
        fontSize=18,
        spaceAfter=30,
        alignment=TA_CENTER,
        textColor=colors.HexColor('#2c3e50')
    )
    
    name_style = ParagraphStyle(
        'CertificateName',
        parent=styles['Normal'],
        fontSize=28,
        spaceAfter=20,
        alignment=TA_CENTER,
        textColor=colors.HexColor('#8B4513')
    )
    
    content_style = ParagraphStyle(
        'CertificateContent',
        parent=styles['Normal'],
        fontSize=14,
        spaceAfter=15,
        alignment=TA_CENTER,
        leading=24
    )
    
    small_style = ParagraphStyle(
        'CertificateSmall',
        parent=styles['Normal'],
        fontSize=10,
        spaceAfter=5,
        alignment=TA_LEFT,
        textColor=colors.HexColor('#666666')
    )
    
    story = []
    
    story.append(Paragraph('荣 誉 证 书', title_style))
    story.append(Spacer(1, 10*mm))
    story.append(Paragraph('CERTIFICATE OF HONOR', subtitle_style))
    story.append(Spacer(1, 15*mm))
    
    recipient_name = user.real_name or user.username
    story.append(Paragraph(f'<b>{recipient_name}</b>', name_style))
    story.append(Spacer(1, 10*mm))
    
    award_name = registration.award.award_name
    award_level = registration.award.get_level_display()
    
    certificate_text = f"""
    兹证明<br/><br/>
    <b>{recipient_name}</b> 同学/团队<br/><br/>
    在 <b>{competition.title}</b> 中<br/><br/>
    表现优异，荣获<br/><br/>
    <b><font color="#8B4513" size="16">{award_level} - {award_name}</font></b><br/><br/>
    特发此证，以资鼓励。
    """
    
    story.append(Paragraph(certificate_text, content_style))
    story.append(Spacer(1, 20*mm))
    
    issue_date = datetime.now().strftime('%Y年%m月%d日')
    
    date_text = f"<b>发证日期：{issue_date}</b>"
    story.append(Paragraph(date_text, content_style))
    story.append(Spacer(1, 15*mm))
    
    qr_img = Image(qr_path, width=40*mm, height=40*mm)
    
    footer_data = [
        [
            Paragraph(f'证书编号：{certificate_number}', small_style),
            qr_img
        ],
        [
            Paragraph(f'防伪码：{security_code}', small_style),
            Paragraph('扫描二维码验证证书真伪', small_style)
        ]
    ]
    
    footer_table = Table(footer_data, colWidths=[100*mm, 70*mm])
    footer_table.setStyle(TableStyle([
        ('VALIGN', (0,0), (-1,-1), 'TOP'),
        ('ALIGN', (1,0), (1,0), 'CENTER'),
    ]))
    
    story.append(footer_table)
    
    doc.build(story, onFirstPage=add_outer_border, onLaterPages=add_outer_border)
    
    certificate = Certificate(
        registration_id=registration.id,
        certificate_number=certificate_number,
        security_code=security_code,
        recipient_name=recipient_name,
        award_name=f"{award_level} - {award_name}",
        competition_title=competition.title,
        file_path=pdf_path,
        qr_code_path=qr_path,
        is_verified=True
    )
    
    return certificate

def verify_certificate(security_code):
    certificate = Certificate.query.filter_by(
        security_code=security_code
    ).first()
    
    if not certificate:
        return None, '证书不存在'
    
    if not certificate.is_verified:
        return None, '证书已被注销'
    
    return certificate, '证书有效'
