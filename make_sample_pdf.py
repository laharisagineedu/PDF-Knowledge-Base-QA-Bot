from pathlib import Path
from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas
BASE = Path(__file__).resolve().parent
out = BASE / "data" / "sample_handbook.pdf"
out.parent.mkdir(exist_ok=True)
c = canvas.Canvas(str(out), pagesize=A4)
w, h = A4
pages = [
    ["NORTHSTAR COLLEGE - FICTIONAL STUDENT HANDBOOK", "Page 1: Library and leave policy",
     "Library hours: Monday to Friday, 8:00 AM to 8:00 PM.",
     "Saturday hours: 9:00 AM to 1:00 PM. The library is closed on Sundays.",
     "Students may borrow up to three books for fourteen days.",
     "Planned leave longer than two consecutive working days requires Head of Department approval."],
    ["NORTHSTAR COLLEGE - FICTIONAL STUDENT HANDBOOK", "Page 2: Medical leave and examinations",
     "Medical leave longer than three consecutive working days should include a medical certificate.",
     "Students should submit leave requests to the class adviser before leave begins where possible.",
     "Students must bring a valid college identity card and hall ticket to examinations.",
     "Students should arrive at least thirty minutes before the examination begins."]
]
for page in pages:
    y = h - 70
    for line in page:
        c.drawString(60, y, line)
        y -= 35
    c.showPage()
c.save()
print(out)
