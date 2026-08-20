from openpyxl import Workbook
from openpyxl.styles import Font, Alignment


def export_resume_to_excel(data, output_path):
    workbook = Workbook()
    sheet = workbook.active
    sheet.title = "Resume"

    section_font = Font(bold=True, size=14)
    label_font = Font(bold=True)

    row = 1

    def add_section(title):
        nonlocal row

        sheet.cell(row=row, column=1, value=title)
        sheet.cell(row=row, column=1).font = section_font
        row += 1

    def add_field(label, value):
        nonlocal row

        sheet.cell(row=row, column=1, value=label)
        sheet.cell(row=row, column=1).font = label_font
        sheet.cell(row=row, column=2, value=value)

        row += 1

    # A — Personal Information
    add_section("A — Personal Information")

    personal = data.get("personal_information", {})

    for key, value in personal.items():
        add_field(key.replace("_", " ").title(), value)

    row += 1

    # B — Summary
    add_section("B — Summary")
    add_field("Summary", data.get("summary"))

    row += 1

    # C — Skills
    add_section("C — Skills")

    for skill in data.get("skills", []):
        name = skill.get("name")
        category = skill.get("category")
        notes = skill.get("notes")

        details = " | ".join(
            str(value)
            for value in [name, category, notes]
            if value
        )

        add_field("Skill", details)

    row += 1

    # D — Experience
    add_section("D — Experience")

    for index, job in enumerate(data.get("experience", []), start=1):
        add_field(
            f"Experience {index}",
            job.get("job_title"),
        )

        add_field("Company", job.get("company"))
        add_field("Location", job.get("location"))
        add_field("Start Date", job.get("start_date"))
        add_field("End Date", job.get("end_date"))
        add_field("Description", job.get("description"))

        row += 1

    # E — Education
    add_section("E — Education")

    for index, education in enumerate(data.get("education", []), start=1):
        add_field(
            f"Education {index}",
            education.get("degree"),
        )

        add_field("Institution", education.get("institution"))
        add_field("Location", education.get("location"))
        add_field("Start Date", education.get("start_date"))
        add_field("End Date", education.get("end_date"))
        add_field("Grade", education.get("grade"))
        add_field("Field of Study", education.get("field_of_study"))

        row += 1

    # F — Projects
    add_section("F — Projects")

    for index, project in enumerate(data.get("projects", []), start=1):
        add_field(
            f"Project {index}",
            project.get("name"),
        )

        add_field("URL", project.get("url"))

        technologies = project.get("technologies", [])

        if isinstance(technologies, list):
            technologies = ", ".join(str(item) for item in technologies)

        add_field("Technologies", technologies)
        add_field("Description", project.get("description"))

        row += 1

    # G — Additional Information
    add_section("G — Additional Information")

    additional_sections = [
        ("Certifications", "certifications"),
        ("Languages", "languages"),
        ("Hobbies and Interests", "hobbies_and_interests"),
        ("Achievements", "achievements"),
        ("Awards", "awards"),
        ("Volunteering", "volunteering"),
        ("Professional Memberships", "professional_memberships"),
        ("Publications", "publications"),
        ("Additional Information", "additional_information"),
    ]

    for label, key in additional_sections:
        values = data.get(key, [])

        if values:
            add_field(label, ", ".join(str(value) for value in values))

    # Formatting
    sheet.column_dimensions["A"].width = 28
    sheet.column_dimensions["B"].width = 100

    for cells in sheet.iter_rows():
        for cell in cells:
            cell.alignment = Alignment(
                vertical="top",
                wrap_text=True,
            )

    sheet.freeze_panes = "A2"

    workbook.save(output_path)
