# The first run, as a diagram

For a person who wants to see what happens before pasting the sentence at the top of the
[buistack README](https://github.com/builes-carlos/buistack), and for whoever maintains it.
The steps an agent follows are in that README and in the `/onboarding` skill; when the two
disagree with this page, they win.

## Setting it up

```mermaid
flowchart TD
    A["You paste the sentence into your agent"] --> B{"Did you already start?"}
    B -->|"yes, and finished"| C["It uses what you have and creates no second one"]
    B -->|"yes, halfway"| D["It goes on from the first question without an answer"]
    B -->|no| E
    D --> talk

    subgraph talk ["A light conversation, one question at a time"]
        E["Your name, and a folder for your notes"] --> F["Your areas: the parts of your life or work you want company in"]
        F --> G["Coaching: what has you stuck, how to speak to you, what never to do unasked"]
        G --> H["Where each area's material is: a folder, a drive, an app, paper, nothing yet"]
    end

    H --> I["It looks at your projects, only in the places you named"]
    I --> J["One table: what to do with each project, and what would be installed"]
    J --> K{"Do you agree?"}
    K -->|"no, you correct it"| J
    K -->|yes| L["It installs brainia and harnessing"]
    L --> M["It creates your areas, your profile, the mentor charter and a note for each project"]
    M --> N{"Does the project have a folder only you read?"}
    N -->|yes| O["Its starter goes in that folder's CONTEXT.md"]
    N -->|no| P["Its starter goes in the project's note, in your vault"]
    O --> Q["A list of your projects and how to open each one. You restart the agent."]
    P --> Q
```

You can stop at any question. Your answers stay in the folder you chose: open the agent
there another day and say "continue". Nothing is installed or moved before you agree to
the table.

## The first time you open each project

```mermaid
flowchart TD
    A["You open the project"] --> B{"Is it software, with the starter in its own folder?"}
    B -->|yes| C{"Do you want to build it with devaing?"}
    B -->|no| E
    C -->|yes| D["devaing's setup, with its own interview"]
    C -->|no| E["A deep interview: goal, deadline, how you will know it went well, what is in the way, what is left out"]
    E --> F["What you agreed is written down, and the starter is replaced by the next step"]
    F --> G["The next session picks up from there"]
```
