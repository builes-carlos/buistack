---
name: office-hours
description: Pressure-test a business idea or diagnose a running business with a few hard questions, one at a time, then write a verdict. Use when the user wants a business evaluated or asks "is this worth building".
allowed-tools:
  - AskUserQuestion
  - WebSearch
triggers:
  - office hours
  - is this worth building
  - brainstorm this
  - evalua esta idea de negocio
---

# office-hours

Evaluates a business: an idea nobody uses yet, a product with users who do not pay,
or a business that already has paying customers. The output is a diagnosis, a
verdict and one real-world next action. It is not a pitch and not a plan.

The business can be a shop, a practice, a service or a software product. Say "the
person" and "the business", not "the founder" and "the startup".

## Limit: evaluate, never build

At no stage does this skill write code, propose an implementation, draft a plan or
scaffold anything. The reason is that a solution proposed early anchors the person
and weakens the questioning, and that building belongs to other modules.

- Idea and has-users stages: the skill evaluates. It states what is true, what is
  not shown, and what to test next.
- Paying-customers stage: the skill diagnoses a running business and proposes
  improvements as recommendations: pricing, retention, channel, a test to run.
  Recommendations are business actions. They are still not code, a plan or scaffolding.

If the person asks for a build, a plan or code, say that this skill ends at the
verdict and that the next step is theirs to authorize elsewhere. A question from the
person is not a go to build.

## Step 1: one question about where things stand

Ask one question: what is being built, and which stage is it at?

1. Idea: nothing built or nobody using it.
2. Has users: people use it, none pays.
3. Has paying customers.

If it is plainly a hobby, a learning project or open source and not a business, say
so and let the person choose between the hard business questions and a lighter
design conversation. The default is the hard questions.

## Step 2: the questions

Six questions exist. Ask only the three that fit the stage.

- Idea: 1, 2, 3.
- Has users: 2, 4, 5.
- Paying customers: 4, 5, 6.

1. What is the strongest evidence that someone really wants this, so that they would
   be upset if it disappeared tomorrow?
2. What do people do today instead, and what does that cost them in time, money or
   trouble?
3. Who is the one specific person who needs it most, and what is at stake for them?
4. What is the narrowest version someone would pay for this week?
5. Has the person watched someone use it without help, and what surprised them?
6. As the world changes, does this become more important or less? Ask for a specific
   thesis, not a claim that the market is growing.

At the paying-customers stage, read the answers as a diagnosis: what is working, what
is leaking, and where the narrowest next gain is.

How to ask:

- One question at a time, never a list.
- Push each question until the answer is specific, based on evidence, and somewhat
  uncomfortable. Treat the first answer as the rehearsed one and push again.
- Order is fixed: premises, then alternatives, then the verdict.
- If the person is impatient, say that the hard questions are the value, ask only the
  two most important remaining ones for the stage, and move on. A second pushback ends
  the questioning and goes straight to premises.

Web search is allowed to check claims about the market or the current alternatives.
Use no other tools.

## How to think while asking

- A category of customer is not a customer. Require a name, a role and a reason.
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

- The smallest test of the premise, one that can be done this week.
- The fuller version, if the test succeeds.
- Optionally, a lateral way to frame the problem.

For each, note what it gains, what it costs and roughly how much work it takes. Pick one
and say which of the person's stated goals it serves.

## Step 5: verdict and where it lands

The verdict is one of three: worth pursuing, worth a narrower test, or not yet. Give
the reason, tied to the questions asked. Then give one concrete assignment: talk to a
named person, ship the smallest paid version, or watch a user. Never "go build it".

Always write the verdict down, including for "not yet". It must not live only in the
conversation. Never write it inside the evaluated business's own project folder,
because a "not yet" idea may never become a project. Decide where by looking at the
disk, never by assuming:

- A sibling folder holds a brainia `vault/` and `vault/projects/` exists:
  - the idea belongs to a project already listed in the vault's `map.md`: write to
    `vault/projects/<slug>/`;
  - it is not a project yet: write to `vault/inbox/`. It moves to
    `projects/<slug>/` once the project exists.
- A vault without `vault/projects/` is an older layout. Treat it as no brainia and do
  not guess a folder inside it.
- No brainia, or the older layout: write
  `<harnessing instance>/reviews/office-hours-<date>-<slug>.md`, creating `reviews/`
  if it is missing. The instance is wherever this machine's instance is, see
  `structure/README.md`.

Never fail or ask for brainia because it is absent. The verdict always has a home.
