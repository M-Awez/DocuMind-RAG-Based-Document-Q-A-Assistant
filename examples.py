"""Create the fictional training documents for a first run."""
from pathlib import Path
import pymupdf

PAGES = [
    "The internship lasts 12 weeks. Orientation takes place in Hyderabad.",
    "The monthly stipend for interns is Rs. 15000. Payment is made by bank transfer.",
    "Each intern must submit a weekly progress report by Friday at 4 PM.",
    "The training lab is in Room 204. Bring your student ID to enter the lab.",
    "To request leave, send an email to your mentor at least two days in advance.",
    "The library opens at 9 AM. Borrowed books must be returned within 14 days.",
    "The final project is a document search assistant. Teams must submit a demo video.",
    "For a laptop repair, open a support ticket with the code TECH-42."
]

TEXTS = {
    "Campus_Shuttle.txt": "The campus shuttle leaves from Gate 3 every morning at 8 AM.\n\n"
                          "The last return shuttle leaves at 6 PM.",
    "Cafeteria_Menu.txt": "The cafeteria serves lunch from 12 PM to 2 PM.\n\n"
                          "The price of a lunch coupon is Rs. 80.",
    "Design_Studio.txt": "The design studio is on the second floor of Block B.\n\n"
                         "Students can book the recording booth for 45 minutes.",
    "Expense_Policy.txt": "Submit travel receipts within 10 days of the trip.\n\n"
                          "The expense form code is EXP-16.",
    "Mentor_Hours.txt": "Mentor meetings take place on Wednesday at 3 PM.\n\n"
                        "Book a slot through the student portal.",
    "Workshop_List.txt": "The Python workshop is held in Hall 6.\n\n"
                         "The SQL workshop is held in Hall 9."
}


def make_examples(folder):
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    for name, text in TEXTS.items():
        if not (folder / name).exists():
            (folder / name).write_text(text, encoding="utf-8")
    target = folder / "Internship_Handbook.pdf"
    if target.exists():
        return
    navy, teal = (0.04, 0.14, 0.26), (0.01, 0.48, 0.51)
    with pymupdf.open() as pdf:
        for number, text in enumerate(PAGES, 1):
            page = pdf.new_page(width=520, height=260)
            page.draw_rect((0, 0, 520, 7), color=None, fill=teal)
            page.insert_text((32, 44), "INTERNSHIP HANDBOOK", fontsize=11,
                             fontname="hebo", color=teal)
            page.insert_text((450, 44), f"{number:02} / 08", fontsize=10, color=navy)
            page.draw_line((32, 60), (488, 60), color=(0.82, 0.88, 0.9))
            page.insert_textbox((32, 89, 487, 201), text, fontsize=19,
                                fontname="helv", color=navy, lineheight=1.32)
            for i in range(8):
                x = 32 + i * 57.5
                color = teal if i == number - 1 else (0.87, 0.92, 0.94)
                page.draw_rect((x, 224, x + 52, 228), color=None, fill=color)
        pdf.save(target)


if __name__ == "__main__":
    make_examples(Path(__file__).parent / "data")
