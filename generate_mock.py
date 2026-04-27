from reportlab.pdfgen import canvas
from reportlab.lib.pagesizes import letter

def generate_mock_resume(filename):
    c = canvas.Canvas(filename, pagesize=letter)
    width, height = letter
    
    # Header
    c.setFont("Helvetica-Bold", 24)
    c.drawString(50, height - 50, "Jane Doe")
    
    c.setFont("Helvetica", 12)
    c.drawString(50, height - 70, "jane.doe@example.com | 555-0199 | github.com/janedoe")
    
    # Left Column (Skills & Education)
    c.setFont("Helvetica-Bold", 14)
    c.drawString(50, height - 120, "Skills")
    c.setFont("Helvetica", 10)
    c.drawString(50, height - 140, "- Python, JavaScript, Go")
    c.drawString(50, height - 155, "- React, Node.js, FastAPI")
    c.drawString(50, height - 170, "- Docker, Kubernetes")
    
    c.setFont("Helvetica-Bold", 14)
    c.drawString(50, height - 210, "Education")
    c.setFont("Helvetica-Bold", 11)
    c.drawString(50, height - 230, "State University")
    c.setFont("Helvetica", 10)
    c.drawString(50, height - 245, "B.S. in Computer Science")
    c.drawString(50, height - 260, "Aug 2018 - May 2022")
    
    # Right Column (Experience)
    c.setFont("Helvetica-Bold", 14)
    c.drawString(250, height - 120, "Experience")
    
    c.setFont("Helvetica-Bold", 11)
    c.drawString(250, height - 140, "Tech Solutions Inc.")
    c.drawString(450, height - 140, "Jun 2022 - Present")
    c.setFont("Helvetica-Oblique", 10)
    c.drawString(250, height - 155, "Software Engineer")
    c.setFont("Helvetica", 10)
    c.drawString(260, height - 170, "• Developed microservices using FastAPI and Docker.")
    c.drawString(260, height - 185, "• Improved API latency by 30% through caching.")
    c.drawString(260, height - 200, "• Led migration from REST to GraphQL.")
    
    c.setFont("Helvetica-Bold", 11)
    c.drawString(250, height - 230, "Startup Hub")
    c.drawString(450, height - 230, "May 2021 - Aug 2021")
    c.setFont("Helvetica-Oblique", 10)
    c.drawString(250, height - 245, "Engineering Intern")
    c.setFont("Helvetica", 10)
    c.drawString(260, height - 260, "• Built internal dashboard with React.")
    c.drawString(260, height - 275, "• Integrated Stripe for payment processing.")
    
    c.save()

if __name__ == "__main__":
    generate_mock_resume("resumes/mock_resume.pdf")
    print("Mock resume generated at resumes/mock_resume.pdf")
