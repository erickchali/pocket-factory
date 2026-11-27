# tasks Specification

## Purpose
How the tasks app behaves today: you can add a task, see all your tasks, and mark one done.

## Requirements
### Requirement: Create a task
The system SHALL create a task from a title of 1 to 200 characters, and a new task SHALL start not done.

#### Scenario: A new task
- **WHEN** a client posts a task with the title "Buy milk"
- **THEN** the API answers 201 with the task, and its `done` is false

#### Scenario: An empty title
- **WHEN** a client posts a task with an empty title
- **THEN** the API answers 422 and no task is created

### Requirement: List tasks
The system SHALL list every task in the order it was created.

#### Scenario: Two tasks
- **WHEN** a client creates "First" and then "Second" and lists the tasks
- **THEN** the list is "First", then "Second"

### Requirement: Mark a task done
The system SHALL let a client set a task's `done` flag.

#### Scenario: Marking a task done
- **WHEN** a client sets `done` to true on an existing task
- **THEN** the API answers 200 and the task's `done` is true

#### Scenario: A task that doesn't exist
- **WHEN** a client sets `done` on a task id that doesn't exist
- **THEN** the API answers 404

### Requirement: Tasks page
The web page SHALL show every task with a checkbox for its `done` flag, and SHALL show an error when the API fails.

#### Scenario: The API is down
- **WHEN** the page loads and the API answers 500
- **THEN** the page shows an alert that includes the status code
