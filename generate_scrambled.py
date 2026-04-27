from reportlab.pdfgen import canvas
from reportlab.lib.pagesizes import letter

def generate_scrambled_resume(filename):
    c = canvas.Canvas(filename, pagesize=letter)
    width, height = letter
    
    # Header
    c.setFont("Helvetica-Bold", 24)
    c.drawString(50, height - 50, "John Smith")
    
    c.setFont("Helvetica", 12)
    c.drawString(50, height - 70, "john.smith@example.com | 555-1234")
    
    # We will draw line by line across both columns to simulate a table layout
    # This guarantees PyMuPDF reads it across instead of down
    
    y = height - 120
    
    # Row 1
    c.setFont("Helvetica-Bold", 14)
    c.drawString(50, y, "Experience")
    c.drawString(350, y, "Education")
    y -= 25
    
    # Row 2
    c.setFont("Helvetica-Bold", 12)
    c.drawString(50, y, "Senior Developer at Acme Corp")
    c.drawString(350, y, "B.S. Information Technology")
    y -= 15
    
    # Row 3
    c.setFont("Helvetica", 10)
    c.drawString(50, y, "Jan 2020 - Present")
    c.drawString(350, y, "University of Technology, 2015-2019")
    y -= 20
    
    # Row 4
    c.drawString(50, y, "- Architected cloud infrastructure in AWS.")
    c.setFont("Helvetica-Bold", 14)
    c.drawString(350, y, "Skills")
    y -= 15
    
    # Row 5
    c.setFont("Helvetica", 10)
    c.drawString(50, y, "- Managed a team of 5 engineers.")
    c.drawString(350, y, "AWS, Python, React, SQL")
    y -= 25
    
    # Row 6
    c.setFont("Helvetica-Bold", 12)
    c.drawString(50, y, "Junior Dev at Beta LLC")
    c.drawString(350, y, "")
    y -= 15
    
    # Row 7
    c.setFont("Helvetica", 10)
    c.drawString(50, y, "June 2019 - Dec 2019")
    c.drawString(350, y, "")
    y -= 20
    
    # Row 8
    c.drawString(50, y, "- Wrote unit tests and fixed bugs.")
    
    c.save()

if __name__ == "__main__":
    generate_scrambled_resume("resumes/scrambled_resume.pdf")
    print("Scrambled resume generated at resumes/scrambled_resume.pdf")
