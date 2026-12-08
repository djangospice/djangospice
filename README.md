# Djangospice

**An Application Framework for Building Django Applications**

Djangospice is an application framework built on top of Django, designed to simplify the development of modular, scalable, and maintainable Django applications.

It extends Django with an opinionated application architecture, reusable infrastructure, and a unified, fluent developer API for building application modules and larger software ecosystems.

Rather than requiring every application to independently implement common infrastructure, Djangospice provides a shared runtime with reusable capabilities for application development, data management, background processing, user interfaces, realtime communication, and integrations.

The objective is to establish a consistent foundation on which developers can build sophisticated Django applications without repeatedly reinventing the same infrastructure.

> **Build the infrastructure once. Let applications focus on their domain.**

---

## Why Djangospice?

Django provides an excellent foundation for building web applications. However, as projects grow, individual applications often accumulate infrastructure that is repeatedly implemented across different modules.

Common examples include:

- Application and module initialization
- Base models and domain abstractions
- Event dispatching and listeners
- Background jobs and task scheduling
- Notifications and realtime communication
- UI components and widgets
- HTTP responses and HTMX integration
- Command-line interfaces
- File and document management
- Data imports and exports
- Tables, lookups, and data presentation
- Forms, validation, and common services

Implementing these capabilities independently across multiple applications introduces duplication, inconsistent patterns, and unnecessary maintenance overhead.

Djangospice addresses this by providing a shared application runtime and a consistent development experience.

With Djangospice:

- Common infrastructure is implemented once and reused across applications.
- Modules follow consistent architectural conventions.
- Developers work with unified and expressive APIs.
- Applications remain focused on their business domains.
- New capabilities can be introduced without rebuilding existing infrastructure.

---

## Architecture

Djangospice sits between Django and the application modules built on top of it.

Its architecture separates fundamental web framework responsibilities, shared application infrastructure, and domain-specific functionality.

```text
             Application Ecosystem
                      │
        ┌─────────────┼─────────────┐
        │             │             │
      Billing      Workflow      Documents
        │             │             │
        └─────────────┼─────────────┘
                      │
               Djangospice
              Application Runtime
                      │
        ┌─────────────┼─────────────┐
        │             │             │
      Models        Events         Jobs
      Services      UI             CLI
      Widgets       Forms          API
      Files         Tables         Realtime
      Imports       Exports        Integrations
                      │
                    Django
                      │
              Python Ecosystem
```

### Architectural Responsibilities

| Layer | Responsibility |
|---|---|
| Python | Programming language and runtime |
| Django | Web framework, ORM, authentication, middleware, and HTTP foundation |
| Djangospice | Shared application infrastructure, runtime services, abstractions, and developer APIs |
| Application Modules | Business logic, domain models, workflows, and application-specific functionality |

Djangospice does not replace Django. It extends Django with an additional application architecture.

---

## Installation

Install Djangospice from PyPI:

```bash
pip install djangospice
```

### Development Installation

Clone the repository:

```bash
git clone https://github.com/djangospice/djangospice.git

cd djangospice
```

Install in editable mode:

```bash
pip install -e .
```

---

## Core Capabilities

Djangospice is organized into reusable infrastructure subsystems. Each subsystem provides a consistent API for functionality commonly required when building Django applications.

### 1. Application Infrastructure

Provides the foundational runtime for organizing and managing application functionality.

It establishes common conventions for:

- Application initialization and bootstrapping
- Module registration and discovery
- Service and component registration
- Application lifecycle management
- Configuration and integration management
- Extensibility and reusable packages

The application infrastructure provides a consistent foundation for building modular Django application ecosystems.

### 2. Database and Models

Provides reusable Django model abstractions and common database infrastructure.

```python
from djangospice.db.models import BaseModel


class Customer(BaseModel):
    name = models.CharField(max_length=255)
```

The database layer aims to eliminate repetitive model infrastructure while preserving native Django ORM functionality.

Applications retain full control over their domain models and relationships.

### 3. Events

Provides a decoupled event-driven architecture for communication between application components.

A component can dispatch an event without knowing which other components will respond to it.

```text
             Application Action
                     │
                     ▼
                   Event
                     │
          ┌──────────┼──────────┐
          ▼          ▼          ▼
       Listener   Listener   Listener
          │          │          │
       Audit     Notification Integration
```

This architecture supports:

- Domain and application events
- Event listeners and subscribers
- Decoupled application communication
- Notifications and auditing
- Third-party integrations
- Background event processing

### 4. Jobs and Scheduling

Provides infrastructure for executing background tasks and scheduling recurring application operations.

The subsystem supports integration with established task-processing infrastructure, including Celery.

Typical use cases include:

- Background job execution
- Delayed job dispatching
- Queue management
- Job retries and failure handling
- Scheduled tasks
- Recurring operations
- Long-running application processes

This allows application modules to delegate asynchronous operations without implementing their own job infrastructure.

### 5. Notifications

Provides reusable notification infrastructure for delivering application notifications through supported channels.

It establishes common abstractions for notification creation, delivery, and integration with other application services.

### 6. Broadcasting and Realtime Communication

Provides abstractions for broadcasting application events and data to users, groups, or other recipients.

For example:

```python
Broadcast.everyone(...)
```

Or:

```python
Broadcast.user(user, ...)
```

This infrastructure supports applications requiring realtime communication through WebSockets and other supported transports.

Typical use cases include:

- Realtime notifications
- Live application updates
- Background job status updates
- Collaborative application interfaces
- User-specific and group broadcasts

### 7. UI Components and Widgets

Provides reusable UI infrastructure for building interactive Django applications.

The component and widget architecture allows application functionality to be encapsulated into reusable units.

Depending on the component, capabilities include:

- Rendering and templates
- Permissions
- Lazy loading
- Refresh behavior
- Caching
- HTTP and HTMX responses
- Data presentation
- Reusable frontend interactions

This allows applications to build consistent interfaces without repeatedly implementing view, template, and interaction logic.

### 8. HTTP Responses and HTMX

Provides unified response and rendering abstractions for Django applications.

HTMX is treated as an application transport that can be integrated into the runtime rather than requiring every module to independently manage its response behavior.

Applications can work with normal HTTP responses as well as HTMX-aware responses.

This makes it possible to build interactive server-driven applications while retaining Django's request-response architecture.

### 9. Tables and Data Presentation

Provides infrastructure for presenting structured application data.

Djangospice builds on established Django tooling where appropriate, including `django-tables2`, while providing higher-level integration with its component and UI architecture.

This supports reusable data presentation across application modules.

### 10. Forms

Provides common form infrastructure for collecting, validating, and processing application data.

It establishes reusable abstractions that can be integrated with Django forms, UI components, and application workflows.

### 11. Lookup and Filters

Provides reusable lookup and filtering infrastructure for searching, selecting, and filtering application data.

This is particularly useful for building consistent data-driven interfaces across different modules.

### 12. Files and Assets

Provides common abstractions for handling files and application assets.

Applications can reuse the framework's file infrastructure rather than independently implementing common storage and file-handling patterns.

### 13. Imports and Exports

Provides reusable infrastructure for importing and exporting application data.

Typical use cases include:

- CSV imports and exports
- Spreadsheet processing
- Bulk data operations
- Structured data exchange
- Application integration pipelines

### 14. CLI

Provides a unified command-line interface for managing Django projects and application modules.

It is designed to support common operational tasks such as:

- Project initialization
- Application installation
- Module management
- Configuration
- Data imports and exports
- Maintenance operations
- Development utilities

The objective is to provide a consistent CLI experience across the Djangospice ecosystem.

### 15. API

Provides reusable infrastructure for exposing application functionality through APIs.

It establishes common integration patterns that application modules can use when exposing their domain functionality to external systems and clients.

### 16. Integrations and Packages

Provides infrastructure for extending applications through reusable integrations and packages.

This creates a foundation for a modular ecosystem in which additional functionality can be developed and distributed independently.

### 17. Utilities and Services

Provides common services, utilities, and reusable abstractions required across application modules.

These capabilities reduce duplication and establish consistent implementation patterns throughout the application ecosystem.

---

## Building Application Modules

Djangospice is not intended to be a standalone business application.

It provides the shared infrastructure on which domain-specific applications are built.

For example:

```text
djangospice
    │
    ├── billing
    ├── notifications
    ├── workflow
    ├── documents
    ├── helpdesk
    ├── CRM
    ├── workforce
    └── other applications
```

Each application is responsible for its own domain models, business rules, and application-specific functionality.

Djangospice provides the common infrastructure used by these applications.

### Example

A billing module can define its own domain models using Djangospice abstractions.

```python
from django.db import models
from djangospice.db.models import BaseModel


class Invoice(BaseModel):
    number = models.CharField(
        max_length=50,
        unique=True,
    )

    amount = models.DecimalField(
        max_digits=12,
        decimal_places=2,
    )
```

The billing module can then use Djangospice infrastructure for:

- Event dispatching
- Background jobs
- Notifications
- UI components
- HTTP responses
- Tables
- File handling
- Data imports and exports

The result is an application that focuses primarily on its business logic rather than repeatedly implementing common infrastructure.

---

## Developer Experience

One of the central goals of Djangospice is to provide a unified and fluent developer experience.

Instead of exposing unrelated implementations for common application capabilities, Djangospice aims to establish consistent APIs and conventions across its subsystems.

Developers should be able to work with application infrastructure through predictable interfaces, reusable abstractions, and well-defined extension points.

This makes it easier to:

- Build new application modules.
- Reuse existing functionality.
- Maintain large Django projects.
- Integrate independent modules.
- Extend the framework.
- Develop reusable packages for the ecosystem.

---

## Philosophy

Djangospice is built around three fundamental principles.

**1. Extend, don't replace.**

Django remains the foundation. Djangospice builds on its proven capabilities rather than attempting to replace the framework.

**2. Reuse infrastructure, not business logic.**

Common application infrastructure belongs in the framework. Domain-specific functionality belongs in application modules.

**3. Consistency through conventions.**

Applications should share a common architectural foundation and developer experience without sacrificing flexibility.

The overall relationship is simple:

```text
             Django
                +
           Djangospice
                +
        Application Modules
                =
      Modular Django Ecosystem
```

---

## Requirements

Djangospice is designed for modern Python and Django applications.

Supported Python and Django versions are defined by the project's package metadata.

---

## Development

Clone the repository:

```bash
git clone https://github.com/djangospice/djangospice.git

cd djangospice
```

Create a virtual environment:

```bash
python -m venv .venv
```

Activate the environment.

**Linux / macOS**

```bash
source .venv/bin/activate
```

**Windows**

```powershell
.venv\Scripts\activate
```

Install the package in editable mode:

```bash
pip install -e .
```

---

## Contributing

Contributions are welcome.

To contribute:

1. Fork the repository.
2. Create a feature branch.
3. Implement your changes.
4. Add or update tests where appropriate.
5. Run the project's test suite.
6. Submit a pull request.

For significant architectural changes, open an issue first to discuss the proposed approach.

---

## License

Djangospice is licensed under the **MIT License**.

See [LICENSE](LICENSE) for the full license text.

---

**Djangospice — Build better Django applications through reusable infrastructure and a unified developer experience.**