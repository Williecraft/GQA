# Library

This repository provides a collection of Python-based tools that provide information retrieval and search functionalities across several domains, with a significant focus on the National Chung Hsing University (NCHU) and public health information.

## Documentation

For detailed information about this project, please refer to:

- **[工具總覽.md](./工具總覽.md)** - Comprehensive tool guide with usage examples (Chinese)
  - Detailed descriptions of all 206+ tools
  - Detailed descriptions of all 206+ tools
  - Usage scenarios and examples
  - Query tips and best practices

- **[SCRAPERS.md](./SCRAPERS.md)** - Web scraping and automated data update system
  - Scraper architecture and implementations
  - Cron job configuration and management
  - Manual scraper execution guide
  - Developing new scrapers

- **[CLAUDE.md](./CLAUDE.md)** - Development environment and configuration guide (Chinese)
  - Python version requirements
  - Package management with uv
  - Environment variable setup
  - Development workflow

## Quick Start

### 1. Install dependencies

```bash
# Install dependencies using uv (recommended)
uv sync
```

### 2. Set up automated data updates (optional)

```bash
# Install cron jobs for automatic data updates
bash scripts/install_cronjobs.sh
```

### 3. Run the tools

```bash
# Run individual tools
uv run python library_tools/library_api.py
uv run python course_tools/course_search_api.py
```

### 4. (Optional) Dependencies of `form_template_generator.py`
```bash
# Install libGL before uv sync 
sudo apt-get install -y libgl1 libglib2.0-0 
```

## Project Overview

This project is a collection of Python-based tools that provide information retrieval and search functionalities across several domains:

-   **Library Services:** Tools for searching books, answering borrowing rule questions, retrieving loan histories, accessing e-learning courses, retrieving library user guides, and viewing library hours and facilities information from the NCHU library.

-   **Course and Module Information:** Search for NCHU courses by various criteria (keyword, department, instructor, type) and retrieve detailed information about course modules and their regulations.

-   **Rule and Regulation Lookup:** Search NCHU school rules using vector-based search, query hospital rules and guidelines, and access structured institutional data.

-   **Activity & News:** Tools for searching school news, library activities, library instruction services, and unified activities across the institution.

-   **African Swine Fever (ASF) Information:** Comprehensive knowledge base including emergency response manuals, FAQs, news, notices, and guidelines for ASF prevention and response.

-   **Hospital Information:** Tools for accessing hospital information, admission procedures, patient rights, care guidelines, fees, services, and more.

The project is built using the `FastMCP` framework, and it uses a combination of local data files (JSON/Excel), external APIs, web scrapers with automated updates, and the Google Gemini API to power its various search and retrieval functions.

## Requirements

-   Python 3.11+
-   `httpx`
-   `mcp[cli]`
-   `requests`
-   `google-generativeai`
-   `bs4`

These dependencies are listed in `pyproject.toml` and locked in `uv.lock`.

## Data Update Automation

This project uses web scrapers to automatically collect and update data from external sources, including school news, library activities, library hours, and OAA staff information. The scraping system is built on a unified `BaseScraper` architecture and can be scheduled using cron jobs for automatic updates.

**Key Features:**
- **Automated Updates**: School news, library activities, and library hours are updated hourly via cron jobs
- **Unified Data Format**: All activity data is automatically merged into a standardized format
- **Security**: Manual update tools have been removed to prevent abuse; all updates run securely in the background
- **Comprehensive Logging**: All scraper execution is logged to the `logs/` directory for monitoring

**Quick Setup:**

To enable automatic data updates, install the cron jobs:

```bash
bash scripts/install_cronjobs.sh
```

The installation script will guide you through the setup process, including path configuration and validation.

**For detailed information** about the scraping system, including:
- Available scrapers and their data sources
- Cron job configuration and management
- Manual scraper execution
- Developing new scrapers

Please refer to **[SCRAPERS.md](./SCRAPERS.md)** for complete documentation.

## Project Structure

```
.
├── activity_tools/       # School and library activity search APIs
├── asf_tools/           # African Swine Fever information tools
├── course_tools/        # Course search and information APIs
├── form_tools/          # Library and OAA forms search APIs
├── hospital_tools/      # Hospital rules and information APIs
├── library_tools/       # Library services APIs
├── module_tools/        # Course module information APIs
├── rule_tools/          # School regulations search APIs
├── staff_tools/         # Library and OAA staff finder APIs
├── teacher_tools/       # Teacher search APIs
├── data/                # Data storage (JSON/Excel files)
│   ├── activities/      # School and library activities
│   ├── asf/            # ASF knowledge base
│   ├── courses/        # Course syllabi
│   ├── forms/          # Library and OAA forms documents
│   ├── hospital/       # Hospital rules
│   ├── library/        # Library guides, hours, and staff data
│   ├── modules/        # Module data
│   ├── oaa/            # OAA staff data
│   ├── rules/          # School rules
│   └── teachers/       # Teacher data (GRB, MOA, ORCID, IR)
├── runners/             # Scraper execution scripts
├── scrapers/            # Web scraper implementations
├── scripts/             # Utility scripts and cron configurations
├── utils/               # Logging and utility functions
├── logs/                # Cron job and scraper logs
├── main.py              # Main entry point
├── pyproject.toml       # Project dependencies
└── uv.lock              # Dependency lock file
```

## Summary of Tools and Capabilities

This project provides access to **270+ tools** across **10 tool categories** and **36 API modules**:

| Category             | Description                                                           | API Modules | Tools   |
| -------------------- | --------------------------------------------------------------------- | ----------- | ------- |
| Library Services     | Book search, loan history, borrowing rules, e-learning, guides, hours, paper upload Q&A | 6           | 29      |
| Form Services        | Library forms, OAA forms, and UIBP forms search and management        | 3           | 16      |
| Staff Finder         | Library, OAA, CS, OIA, and R&D Office staff search by responsibilities | 5           | 17      |
| Activities & News    | School news, library activities, unified activities search            | 1           | 11      |
| Course Management    | Course search by keyword, department, instructor, type, time, syllabus, SDG; multi-semester & selectable courses; GE course search by domain/group; cross-program & education program courses | 5           | 82      |
| Teacher Search       | Teacher search by name, department, college, research area; GRB/MOA projects; ORCID data; IR authors | 6           | 55      |
| Hospital Information | Admission guide, patient rights, fees, services, discharge            | 1           | 12      |
| Modules              | Domain module listing by college/department, keyword search, course list, certification requirements, regulations | 2           | 10      |
| International Affairs | Dual degree & partner universities search by continent/country/degree/program; agreement info and regulations | 2           | 5       |
| CDTL (Teaching Dev.) | Teaching plan applications listing & detail for teachers and students; file download links | 1           | 2       |
| OAA Rules            | Vector-based semantic search for NCHU OAA regulations; UIBP (校學士) FAQ & apply process | 3   | 11      |
| ASF Information      | Emergency response, FAQs, knowledge base, news, notices               | 5           | 34      |
| **Total**            |                                                                       | **36**      | **270+** |

### Tools Inventory

| Tool Name                       | Main Function                        | File Path                                          |
| ------------------------------- | ------------------------------------ | -------------------------------------------------- |
| **nchu_library**                | Book search & loan history           | `library_tools/library_api.py`                     |
| **borrow_rules**                | Borrowing rules Q&A (Gemini AI)      | `library_tools/borrow_rules_api.py`                |
| **library_guide**               | Library manual/guide search          | `library_tools/library_guide_api.py`               |
| **library_elearning**           | E-learning course search             | `library_tools/library_elearning_api.py`           |
| **library_hours**               | Library opening hours                | `library_tools/library_hours_api.py`               |
| **library_instruction_service** | Library activities/workshops         | `library_tools/library_instruction_service_api.py` |
| **nchu_paper_upload_qa**        | Paper upload Q&A semantic search     | `library_tools/library_paper_upload_qa_api.py`     |
| **nchu_library_staff**          | Library staff search                 | `staff_tools/library_staff_search_api.py`          |
| **nchu_library_forms**          | Library forms & documents search     | `form_tools/library_forms_api.py`                  |
| **nchu_oaa_forms**              | OAA forms & documents search         | `form_tools/oaa_forms_api.py`                      |
| **nchu_oaa_staff**              | OAA staff finder                     | `staff_tools/oaa_staff_finder_api.py`              |
| **nchu_cs_staffs**              | CS department staff finder           | `staff_tools/cs_staff_finder_api.py`               |
| **nchu_oia_staffs**             | OIA (International Affairs) staff finder | `staff_tools/oia_staff_finder_api.py`              |
| **nchu_rdoffice_staffs**        | R&D Office staff finder              | `staff_tools/rdoffice_staff_finder_api.py`         |
| **course_search**               | Course search (multi-semester, syllabus, SDG) | `course_tools/course_search_api.py`                |
| **nchu_ge_course_search**       | GE course search by domain/group (multi-semester) | `course_tools/ge_course_search_api.py`             |
| **micro_ge_courses**            | Micro general education courses      | `course_tools/micro_ge_search_api.py`              |
| **nchu_cross_program_course_search** | Cross-program (學分學程) course search | `course_tools/cross_program_courses_search_api.py` |
| **nchu_education_course_search** | Education program (教育學程) course search | `course_tools/education_courses_search_api.py`     |
| **nchu_teacher_search**         | Teacher search by name, dept, research area | `teacher_tools/teacher_search_api.py`              |
| **nchu_grb_projects_search**    | GRB government research projects search | `teacher_tools/grb_projects_search_api.py`         |
| **nchu_moa_projects_search**    | MOA agricultural projects search | `teacher_tools/moa_projects_search_api.py`         |
| **nchu_orcid_search**           | ORCID researcher data search    | `teacher_tools/orcid_search_api.py`                |
| **nchu_course_teachers_search** | Course teachers data search     | `teacher_tools/course_teachers_search_api.py`      |
| **nchu_ir_search**              | Institutional Repository authors search | `teacher_tools/nchu_ir_search_api.py`              |
| **nchu_oaa_regulations**        | NCHU OAA regulations semantic search | `rule_tools/oaa_regulations_api.py`                |
| **nchu_uibp_faq**               | UIBP (校學士) FAQ semantic search    | `rule_tools/uibp_faq_search_api.py`                |
| **nchu_uibp_apply**             | UIBP (校學士) apply process query    | `rule_tools/uibp_apply_api.py`                     |
| **nchu_uibp_forms**             | UIBP (校學士) forms search           | `form_tools/uibp_forms_api.py`                     |
| **nchu_uibp_apply**             | UIBP (校學士) apply process query    | `rule_tools/uibp_apply_api.py`                     |
| **nchu_uibp_forms**             | UIBP (校學士) forms search           | `form_tools/uibp_forms_api.py`                     |
| **nchu_course_modules**         | Cross-domain modules                 | `module_tools/modules_search_api.py`               |
| **nchu_module_course**          | Domain module listing, search, course list & certification requirements | `module_tools/module_course_api.py`   |
| **nchu_dual_degree**            | Dual degree partner university search & agreement info | `oia_tools/dual_degree_api.py`        |
| **nchu_partner_universities**   | Partner universities search by continent/country/program (445 schools) | `oia_tools/partner_universities_api.py` |
| **nchu_cdtl**                   | CDTL teaching plan applications list & detail with file links | `cdtl_tools/cdtl_applications_api.py`  |
| **unified_activities**          | Unified activities search            | `activity_tools/unified_activities_api.py`         |
| **nchu_hospital_rules**         | Hospital rules & admission           | `hospital_tools/hospital_rule_api.py`              |
| **asf_faq**                     | ASF FAQ search                       | `asf_tools/asf_faq_api.py`                         |
| **ASF_Emergency_Response_API**  | ASF emergency manual                 | `asf_tools/asf_emergency_response_api.py`          |
| **asf_knowledge**               | ASF knowledge base                   | `asf_tools/asf_knowledge_api.py`                   |
| **asf_notices**                 | ASF notices search                   | `asf_tools/asf_notices_api.py`                     |
| **asf_news**                    | ASF news search                      | `asf_tools/asf_news_api.py`                        |

## License

This project is provided as a simple example and does not include any specific license.
