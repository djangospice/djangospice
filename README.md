# Djangospice

Djangospice is an application runtime framework built on top of Django, extending its capabilities with additional tools, abstractions, and development features that make building modern, scalable, and maintainable applications more productive.

Django is already a powerful and mature web framework. Djangospice builds on that strength rather than reinventing it. It preserves Django's flexibility, conventions, and ecosystem while bringing together additional capabilities that developers commonly need when building sophisticated applications.

Think of Django as the foundation and Djangospice as everything extra that makes the experience richer.

From background processing and event-driven architecture to reusable components, real-time communication, frontend interactions, APIs, and application tooling, Djangospice brings more of the application development experience together under one roof.

**You get Django, with more of what you need.**

## What is Djangospice?

Django provides the essential ingredients for building web applications. Djangospice adds more to the mix.

As applications grow, developers often introduce additional packages, tools, abstractions, and custom implementations to support different application requirements.

Djangospice brings many of these capabilities together into an integrated application runtime, providing reusable functionality and consistent development patterns without taking away the freedom that makes Django great.

Djangospice introduces a collection of capabilities, including:

- **Widgets** – Reusable application widgets.
- **Responses** – Consistent response handling.
- **Jobs** – Background job processing.
- **Events** – Event-driven application architecture.
- **Sockets** – Real-time application communication.
- **Executables** – Reusable executable application units.
- **Notifications** – Application notification capabilities.
- **Plugins** – Modular application extensions.
- **Assets** – Frontend asset management.
- **Tables** – Structured data presentation.
- **Models** – Extended model capabilities.
- **Exports and Imports** – Data exchange functionality.
- **Lookup** – Reusable lookup functionality.
- **Filters** – Structured data filtering.
- **Forms** – Application form capabilities.
- **CLI** – Framework command-line tools.
- **API** – API development capabilities.
- **Components** – Reusable application components.
- **SpiceJs** – JavaScript capabilities for interactive applications.

Each capability builds upon Django and works alongside its existing functionality.

Djangospice does not aim to replace the tools that make Django successful. It aims to give developers more capabilities, more convenience, and more ways to build.

## Why Djangospice?

Django gives developers tremendous flexibility. However, building large applications often means assembling multiple tools, establishing project conventions, implementing reusable abstractions, and integrating different application capabilities.

Djangospice brings these elements closer together.

Rather than starting from scratch every time, developers can use an integrated collection of capabilities designed to work within the Django ecosystem.

**Built on Django**

Djangospice is built on Django. You retain Django's ORM, middleware, views, templates, authentication, URL routing, management commands, and extensive third-party ecosystem.

Your Django knowledge remains relevant. Your existing applications remain Django applications.

**More Capabilities, One Environment**

Djangospice brings commonly needed application development capabilities into a cohesive runtime.

Background jobs, events, notifications, components, APIs, frontend interactions, and other tools are available through an integrated development experience.

**Modular by Design**

Not every application needs every capability.

Djangospice encourages modular development through reusable components, packages, and application-level functionality. Developers can adopt the capabilities their projects require and extend them as their applications grow.

**Productivity Without Compromise**

Djangospice aims to reduce repetitive implementation work through established conventions, reusable functionality, and integrated tooling.

The objective is to make working with Django more productive without sacrificing its flexibility.

**Open and Extensible**

Djangospice embraces the openness of the Django ecosystem.

Developers can create their own packages, components, integrations, and application capabilities while continuing to use existing Django libraries and conventions.

## Djangospice and Django

The relationship is simple:

- **Django** provides the foundation.
- **Djangospice** adds the toppings.
- **Third-party packages** bring additional ingredients from the wider ecosystem.
- **Developers** decide how everything comes together.

Djangospice extends the world Django has already established. It adds the extra ingredients, tools, capabilities and conveniences that make building Django applications more enjoyable and powerful.

You do not need to abandon your Django knowledge, change your understanding of web development, or learn an entirely different framework.

If you know Django, you already have the foundation for Djangospice.

## Who is Djangospice for?

Djangospice is designed for developers and teams who want to build more capable Django applications.

It is particularly useful for:

- Django developers building modern web applications.
- Development teams building complex business applications.
- Organizations developing enterprise information systems.
- Developers looking for reusable application architecture.
- Teams seeking consistent development conventions across projects.
- Developers creating reusable Django extensions and packages.

Whether you are building a small application or a large enterprise platform, Djangospice provides additional capabilities to enrich your development experience.

## The Djangospice Philosophy

Djangospice is guided by a simple idea: **make Django development richer without taking away what makes Django great.**

Our philosophy rests on four principles:

1. **Django First.** Respect Django's foundations, conventions, and ecosystem.
2. **Modularity.** Build reusable, independent, and maintainable application capabilities.
3. **Integration.** Bring commonly needed development tools together into a cohesive environment.
4. **Developer Experience.** Make building Django applications more productive, expressive, and enjoyable.

Above all, Djangospice believes that great software development should not require reinventing the same ingredients for every project.

Django gives us an excellent foundation. Djangospice makes it even richer.

# Installation

Djangospice can be installed using Python's package manager, pip.

The main `djangospice` package includes the Djangospice command-line interface (`djangospice-cli`) as a dependency. This means that installing Djangospice provides both the framework runtime and the CLI tools required to create projects and generate application boilerplates.

## Requirements

Before installing Djangospice, ensure your development environment meets the following requirements:

| Requirement | Version / Description |
|---|---|
| Python | 3.12 or later |
| Node.js | Required for frontend development |
| npm | Required for frontend dependency management |
| PostgreSQL | Recommended database, or another supported database |
| Redis | Required for background jobs and real-time features |

## Installing Djangospice

Install Djangospice using pip:

```bash
pip install djangospice
```

This installs:

- Djangospice framework runtime.
- Djangospice CLI.
- Required Python dependencies declared by the packages.

You can now use the `djangospice` command to access the framework's command-line tools.

## Installing the CLI Independently

The Djangospice CLI can also be installed independently:

```bash
pip install djangospice-cli
```

This option is useful when you only need the command-line tools for generating projects and application boilerplates without explicitly installing the framework runtime as a separate package.

## Verifying the Installation

Verify that Djangospice is installed:

```bash
pip show djangospice
```

Verify that the CLI is available:

```bash
djangospice --help
```

The CLI displays the available framework commands and their usage.

## Updating Djangospice

To upgrade Djangospice to the latest available version:

```bash
pip install --upgrade djangospice
```

This also updates the CLI dependency according to the package's declared dependency requirements.

To upgrade the CLI independently:

```bash
pip install --upgrade djangospice-cli
```

**Djangospice — An extension of Django. Fluent. Elegant. Beyond.**


