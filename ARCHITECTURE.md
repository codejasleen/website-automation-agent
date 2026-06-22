# Architecture

## Overview

The Website Automation Agent follows a modular architecture where browser automation logic is separated from browser interaction logic. The agent is responsible for deciding the sequence of actions required to complete the task, while the browser controller executes those actions using Playwright.

```
                 +----------------------+
                 |      main.py         |
                 +----------+-----------+
                            |
                            v
                 +----------------------+
                 | WebsiteAutomationAgent|
                 +----------+-----------+
                            |
                            v
                 +----------------------+
                 | BrowserController    |
                 +----------+-----------+
                            |
                            v
                 +----------------------+
                 |     Playwright       |
                 +----------+-----------+
                            |
                            v
                 +----------------------+
                 | Chromium Browser     |
                 +----------------------+
```

---

# Component Responsibilities

## WebsiteAutomationAgent (Decision Layer)

The `WebsiteAutomationAgent` is responsible for the overall automation workflow. It determines which actions should be performed to accomplish the target task.

Its responsibilities include:

* Opening the browser
* Navigating to the target webpage
* Locating the required form elements
* Filling the form with predefined values
* Capturing screenshots during execution
* Handling exceptions
* Closing the browser safely

The agent does not directly manipulate browser internals; instead, it delegates browser operations to the `BrowserController`.

---

## BrowserController (Browser Interaction Layer)

`BrowserController` is a thin wrapper around Playwright that exposes reusable browser operations.

Supported operations include:

* Open Browser
* Navigate to URL
* Click
* Double Click
* Scroll
* Send Keys
* Capture Screenshot

Keeping browser interactions inside a dedicated controller makes the code easier to maintain and allows the automation logic to remain independent of Playwright-specific implementation details.

---

## Automation Workflow

The automation follows a deterministic workflow:

1. Launch Chromium browser.
2. Navigate to the target webpage.
3. Scroll until the required form is visible.
4. Locate the required form fields.
5. Fill each field with predefined values.
6. Capture screenshots after major actions.
7. Save execution logs.
8. Close the browser.

---

# Intelligent Element Detection

Instead of relying on fixed screen coordinates, the agent uses Playwright's semantic locator strategies to identify page elements.

The search order is:

1. Label
2. Placeholder
3. Accessible Role
4. Name Attribute
5. ID Attribute
6. CSS Selector
7. Generic Input/Textarea fallback

Using semantic selectors makes the automation significantly more reliable than coordinate-based interaction because it is resilient to layout and screen resolution changes.

---

# Design Decisions

## Modular Design

The project separates decision-making logic from browser interaction. This improves readability, maintainability, and allows individual components to be modified independently.

---

## Semantic Selectors

Rather than using fixed mouse coordinates, semantic selectors (`get_by_label`, `get_by_placeholder`, etc.) are used to locate elements. This approach is more stable and adaptable to minor UI changes.

---

## Screenshot Verification

Screenshots are captured throughout execution and stored in a timestamped directory. They provide visual confirmation that each automation step completed successfully.

---

## Logging

Every significant action performed by the agent is recorded in `agent.log`, including:

* Browser launch
* Navigation
* Form detection
* Form filling
* Screenshot creation
* Errors (if any)

These logs simplify debugging and make the execution flow easy to follow.

---

# Error Handling

The agent uses exception handling to recover gracefully from failures such as:

* Browser launch failures
* Navigation timeouts
* Missing elements
* Unexpected Playwright exceptions

The browser is always closed using a `finally` block to ensure proper resource cleanup.

---

# Configuration

Application settings are stored centrally in `config.py`.

The configuration includes:

* Browser mode (headed/headless)
* Viewport dimensions
* Navigation timeout
* Target URL
* Form values to be entered

Centralizing configuration allows the automation to be easily adapted to different webpages or form data without modifying the automation logic itself.
