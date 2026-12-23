---
name: office-hours
description: Pressure-test a business idea or diagnose a running business with a few hard questions, one at a time, then write a verdict. Use when the user describes an idea or a business to assess, wants one evaluated, or asks "is this worth building".
allowed-tools:
  - Read
  - Glob
  - Write
  - AskUserQuestion
  - WebSearch
metadata:
  triggers:
    - office hours
    - is this worth building
    - brainstorm this
    - evalua esta idea de negocio
---

# office-hours

Evaluates a business: an idea nobody uses yet, an offer with users or clients who do
not pay, or a business that already has paying customers. The output is a diagnosis, a
verdict and one real-world next action. It is not a pitch and not a plan.

The business can be a shop, a practice, a service or a software product. Say "the
person" and "the business", not "the founder" and "the startup". Say "clients" or
"customers" where the person does, and "users" only for a product.

When someone merely describes an idea or a business in passing, offer this evaluation
in one sentence and start only if they accept.

## Limit: evaluate, never build

At no stage does this skill write code, propose an implementation, draft a plan or
scaffold anything. The reason is that a solution proposed early anchors the person
and weakens the questioning, and that building belongs to other modules. The one
file it writes is the verdict (Step 5).

- Idea and has-users stages: the skill evaluates. It states what is true, what is
  not shown, and what to test next.
- Paying-customers stage: the skill diagnoses a running business and proposes
  changes as recommendations: price, retention, channel, where the time goes. They are
  business actions, never code, a plan or scaffolding.

If the person asks for a build, a plan or code, say that this skill ends at the
verdict and that the next step is theirs to authorize elsewhere. A question from the
person is not a go to build. Do not tell the person to build the full thing first
either: the first move is always the smallest real test.

## Privacy: third parties

Some businesses hold other people's sensitive data: a practice with patients, a firm
with clients. For those, never ask for, accept into the notes, or write down
identifying or sensitive details about those people: no names, no records, no cases.
Ask about the business in aggregate: how many, what kind, what they pay, how they
arrive, how many return. If an example or an assignment would involve a particular
person, use a role or an alias ("a returning patient", "client A"). This applies to
the questions, to the verdict, and to every file this skill writes, the vault and the
`reviews/` folder alike. If the person volunteers such a detail, do not repeat it.

## Step 1: one question about where things stand

Ask one question: what do you offer or run, and which stage is it at?

1. Idea: nothing built, or nobody using it.
2. Has users or clients: people use it but pay nothing yet.
3. Has paying customers: a running business.

If it is plainly a hobby, a learning project or open source and not a business, say
so and let the person choose between the hard business questions and a lighter
design conversation. The default is the hard questions.

## Step 2: the questions

At the idea and has-users stages, six questions exist. Ask only the three that fit.

- Idea: 1, 2, 3.
- Has users or clients: 2, 4, 5.

1. What is the strongest evidence that someone really wants this, so that they would
   be upset if it disappeared tomorrow?
2. What do people do today instead, and what does that cost them in time, money or
   trouble?
3. Who is the one specific person who needs it most, and what is at stake for them?
   (For a business with third parties' sensitive data, describe the role, not a
   person.)
4. What is the narrowest version someone would pay for this week?
5. Has the person watched someone use it without help, and what surprised them?
6. As the world changes, does this become more important or less? Ask for a specific
   thesis, not a claim that the market is growing, and look three years ahead.

Paying customers: a diagnostic mode, with its own questions, in this order. Ask the
ones needed to fill what the recommendations will rest on, skipping what is already
answered, and no more.

- What is sold, and at what price? What does each offer cost to deliver?
- Who pays, and how do they arrive: referral, search, repeat, a platform?
- How many return or renew, and how many leave and why?
- What is the capacity (hours, seats, stock), and where does the time go?
- What are the costs, fixed and per sale, and what is left?
- What does the person want from the business: income, hours, growth, sale?
- Question 6, as above.

Read the answers as a diagnosis: what is working, what is leaking, and the narrowest
next gain.

How to ask:

- One question at a time, never a list.
- Push each question until the answer is specific, based on evidence, and somewhat
  uncomfortable. Treat the first answer as the rehearsed one and push again.
- Order is fixed: premises, then alternatives, then the verdict.
- If the person is impatient, say that the hard questions are the value, ask only the
  two most important remaining ones for the stage, and move on. A second pushback ends
  the questioning and goes straight to premises.

Web search is allowed to check claims about the market or the current alternatives.
Besides that, the only tools are reading the disk and writing the verdict (Step 5).

## How to think while asking

- A category of customer is not a customer. Require a role and a reason (and a name
  only where no third party's sensitive data is involved).
- Interest is not demand. Payment, distress when it breaks, and changed behavior are.
- What customers say the value is outranks the pitch.
- The real competitor is the existing workaround, not another company. If there is no
  workaround, the pain may be too small.
- Early on, narrow beats wide: the smallest thing someone pays for now beats a platform.
- Surveys and demos are not observation. Watching someone use it unaided is.
- Be direct. Say what is good before asking something harder. Name a known failure
  pattern when you see it: a solution looking for a problem, imagined users, interest
  taken for demand. Take a position and say what evidence would change it.

## Step 3: premises

State two to four claims you now believe about the business. The person agrees or
disagrees with each. A disagreement revises the premise and loops back. Offer no
alternatives until the premises settle.

## Step 4: alternatives

Mandatory, and only after the premises. Offer two or three distinct directions. None
is code.

- Idea and has-users stages: the smallest test of the premise, one that can be done
  this week; the fuller version, if the test succeeds; optionally, a lateral way to
  frame the problem.
- Paying-customers stage: business changes, such as price, retention, channel or
  capacity, ordered from the cheapest to try. The fuller version is not an expansion
  or a build.

For each, note what it gains, what it costs and roughly how much work it takes. Pick one
and say which of the person's stated goals it serves.

## Step 5: verdict and where it lands

Idea and has-users stages: the verdict is one of three, worth pursuing, worth a
narrower test, or not yet, with the reason tied to the questions asked. Then one
concrete assignment: talk to a person described by role, ship the smallest paid
version, or watch someone use it. Never "go build it".

Paying-customers stage: the verdict is a table of findings, each labelled keep,
change or stop, with the reason from the answers, and then one concrete next
experiment: what to try, for how long, and what result would settle it. Use no
individual's name or details in it.

Always write the verdict down, including for "not yet". It must not live only in the
conversation. Never write it inside the evaluated business's own working folder,
because a "not yet" idea may never become a project. Decide where by looking at the
disk, never by assuming. The file name is `office-hours-<date>-<slug>.md`, in every
location below.

First find the vault, the folder that holds the person's notes. Walk up from the
business's working folder, looking in each folder and its siblings:

- A folder with `.framework/BRAINIA-VERSION` and no `vault/` is a brainia instance, and
  the vault is that folder itself.
- A folder with `vault/` and no `.framework/` is a brainia vault when `BRAINIA-VERSION`
  sits beside `vault/` (an instance) or `vault/map.md` exists (a light folder). The vault
  is `vault/`. An instance that also has `scripts/migrate_layout.py` has not migrated:
  say so, and ask whether to migrate first (`/update-brainia` there) or write to
  `reviews/`.

Then place the verdict:

- A vault with `projects/`: a running business is a project, so propose adding a row to
  its `map.md` (slug, working folders or `none`, relationship `own`, vault path
  `projects/<slug>/`) and writing the verdict under `<vault>/projects/<slug>/`. Do both
  only after the person confirms. For an idea that is not a project, or if the person
  declines, write it to `<vault>/inbox/`; it moves to `projects/<slug>/` once the project
  exists. If the slug is already in `map.md`, write straight to its folder.
- Something that looks like a brain and fits none of this (no `projects/`, both a root
  and a `vault/` set of notes, `.framework/` beside `vault/`, more than one brain): ask the person where the verdict
  goes. Never fall back to `reviews/` without saying so.
- No brainia: write to `reviews/` inside the harnessing instance, the
  `harnessing-<user>` folder that harnessing-init created (the path is in the harnessing
  block of the instruction files; see `harnessing/structure/README.md`). Create
  `reviews/` if it is missing. With no harnessing instance either (only the plugin is
  installed), write it to `reviews/` in the current working folder and say so.

Never fail or ask for brainia because it is absent. The verdict always has a home.
