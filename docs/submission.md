# CivicBridge – Making Scholarship Discovery Easier for Every Student

## Inspiration

Scholarships can make a huge difference in a student's education, but finding the right scholarship is not always easy. Students often have to search across multiple government websites, read lengthy eligibility guidelines, understand different requirements and figure out which documents they need.

We noticed that many students miss opportunities not necessarily because they are ineligible, but because they are unaware of the available scholarships or find the application process confusing.

This gave us the idea of building **CivicBridge**, a scholarship discovery and guidance platform focused on helping undergraduate and postgraduate students, particularly in Gujarat, find relevant scholarship opportunities and understand the process more easily.

Our goal was simple: instead of making students search through multiple sources and figure everything out themselves, we wanted to bring scholarship information and guidance together in one place.

## What it does

CivicBridge is designed as a centralized platform where students can explore scholarships, understand eligibility requirements and get guidance about the documents they may need.

The platform focuses on the following features:

- **Scholarship Discovery:** Students can browse available scholarships, search for opportunities and explore scholarship details in one place.

- **Eligibility Assessment:** Our rule-based C1 eligibility engine evaluates student information against defined scholarship criteria and provides one of three outcomes: `potentially_eligible`, `not_eligible`, or `insufficient_information`. It helps students understand their eligibility without making unsupported promises about scholarship approval.

- **Document Guidance:** Students can view scholarship-specific document requirements through an organized checklist (with English, Gujarati, and Hindi interface support), making it easier to understand what they may need before applying.

- **AI Scholarship Assistant:** We developed a conversational assistant experience to help students understand scholarship information and get guidance. The current demo uses a deterministic, grounded fallback because external LLM providers are disabled. This allows us to demonstrate the assistant workflow without depending on paid AI API calls.

- **Student Dashboard:** Provides a centralized starting point for students, highlighting available scholarship information, published deadlines and quick access to scholarship discovery, document guidance and the assistant.

We wanted the platform to do more than simply display a list of scholarships. It should help students understand what opportunities exist and what they need to do next.

## How we built it

We approached CivicBridge by first planning its architecture and defining the responsibilities of its different services before moving into implementation.

For the frontend, we used **Next.js and TypeScript** to build the student-facing portal. We focused on keeping the interface straightforward, responsive and easy to navigate across desktop, tablet and mobile devices.

For the backend, we used **Python and FastAPI** to develop two separate services:

- **Citizen Portal:** Handles student-facing authentication and session functionality.
- **Scholarship Services:** Handles scholarship discovery, eligibility evaluation, document requirements and assistant-related functionality.

We used **PostgreSQL** for structured application data and **pgvector** to support vector-based information retrieval. The application also uses **Docker** to organize and run its services consistently.

One of our important architectural decisions was to keep the Citizen Portal and Scholarship Services separate. This modular approach makes individual services easier to test, maintain and extend.

We also implemented a dedicated rule-based eligibility engine. We wanted eligibility decisions to be based on defined scholarship criteria rather than allowing an AI model to make unsupported promises about whether a student would receive a scholarship.

## Technical Highlights

Beyond the user-facing features, we focused on building a secure and maintainable application.

- **Deterministic Eligibility Engine:** The C1 engine produces three explicit outcomes: potentially eligible, not eligible and insufficient information. It does not claim to provide official scholarship approval.

- **Same-Origin API Proxies:** Next.js API proxies connect the frontend to the backend services without exposing internal backend URLs directly in browser-side application code.

- **Separate Session Handling:** Portal authentication and assistant conversations use separate session cookies, helping maintain clear boundaries between different application responsibilities.

- **Privacy and Sensitive Data Protection:** Sensitive information such as Aadhaar numbers, PAN details, phone numbers, email addresses, OTPs and UPI identifiers is detected and redacted before assistant processing.

- **Secure Session and Request Handling:** We implemented HttpOnly session cookies, CSRF protections and Origin validation to strengthen application security.

- **Verified Scholarship Data:** The current demo includes five verified Gujarat and central scholarship schemes. Draft or unverified schemes are excluded from public discovery, and deadlines that have not been officially published are explicitly identified as such.

- **Containerized Architecture:** Docker organizes the frontend, backend services and separate PostgreSQL databases, making local development and testing more consistent.

## Challenges we ran into

Building CivicBridge was not just about developing individual pages or APIs. One of the biggest challenges was making different services work together reliably.

Some of the challenges we worked through included:

- Designing a clean architecture with separate frontend and backend responsibilities.
- Integrating the student portal with scholarship APIs without introducing unnecessary dependencies.
- Making eligibility evaluation consistent and predictable.
- Handling authentication, sessions, authorization and API security.
- Ensuring that scholarship information and assistant responses remain grounded in available data.
- Testing the application across different screen sizes and handling edge cases such as unavailable services, invalid requests and empty results.

We also spent considerable time improving the security and reliability of the backend. This included input validation, privacy safeguards, rate limiting and safer handling of assistant conversations.

Another important lesson was that an application should not depend entirely on external AI services to remain usable. Keeping a deterministic fallback allowed us to test and demonstrate important assistant workflows without requiring paid API calls.

These challenges helped us understand that building a reliable application involves much more than making individual features work. Every service needs to communicate correctly, handle failures and protect the information it processes.

## Accomplishments that we're proud of

One of our biggest achievements with CivicBridge is that we went beyond building a simple scholarship listing website. We designed and developed an integrated student-facing platform that brings scholarship discovery, eligibility assessment and student guidance together.

Here are some of the accomplishments we're particularly proud of:

- **Built the core student-facing portal:** Developed a responsive Next.js application with dedicated pages for scholarship discovery, scholarship details, eligibility assessment, documents, dashboard and the assistant.

- **Designed a separate backend architecture:** Organized the application into independent Citizen Portal and Scholarship Services backends, making the system easier to maintain and extend.

- **Implemented a rule-based eligibility engine:** Built a structured eligibility evaluation system that checks student information against scholarship criteria instead of relying on AI-generated decisions.

- **Integrated scholarship discovery with real backend APIs:** Connected the frontend to Scholarship Services and replaced sample scholarship data in the main discovery workflows with actual API responses.

- **Focused on responsible AI integration:** Designed the assistant around grounded scholarship information and deterministic fallback behavior, avoiding unsupported claims about scholarship eligibility or approval.

- **Prioritized security and privacy:** Worked on authentication, session handling, input validation, rate limiting, sensitive-data protection and safer assistant interactions.

- **Built a containerized application:** Used Docker to organize the frontend, backend services and separate PostgreSQL databases, making local setup and testing more consistent.

- **Improved responsiveness and accessibility:** Worked on the user experience across mobile, tablet and desktop screen sizes.

What makes us most proud is the amount of learning involved in taking CivicBridge from an initial idea to an integrated application. We had to think about architecture, databases, backend services, frontend integration, security and testing rather than focusing on just one part of development.

For us, CivicBridge is more than a technical project. It is an attempt to use technology to make educational opportunities easier to discover and understand.

## What we learned

Working on CivicBridge helped us understand how much planning goes into building a complete software product.

We learned to think beyond individual features and consider the entire system: database design, API contracts, authentication, service communication, error handling, testing and deployment architecture.

We also learned that AI should be used responsibly, especially in applications that influence important decisions. In CivicBridge, scholarship eligibility is handled through explicit rules, while the assistant is intended to support students with information and guidance rather than make final decisions on their behalf.

We gained practical experience in designing modular backend services, integrating APIs, containerizing applications with Docker and testing how different components work together.

Most importantly, this project reminded us that technology is most meaningful when it solves a problem people actually face.

## What's next for CivicBridge?

We want to continue improving CivicBridge by expanding scholarship coverage, strengthening the guidance experience, improving retrieval and assistant capabilities, and collecting feedback from students.

We also want to explore better ways of keeping scholarship information updated and making the platform useful to students from different educational backgrounds.

Our long-term vision is to make scholarship discovery less confusing and more accessible, so students can spend less time searching for opportunities and more time focusing on their education.

**CivicBridge is our attempt to connect students with opportunities that could make a difference in their academic journey.**
