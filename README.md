<picture>
  <source media="(max-width: 600px)" srcset="art/hero-phone.svg">
  <img src="art/hero.svg" width="100%" alt="I think inside the box. So did the cat. A black cat in round glasses looks out of a cardboard box marked “do not observe”, one eye open and one crossed out. I’m Aryan. I build AI agent systems, and test how they fail.">
</picture>

<br>

Until you look, every system is both working and broken. So I look: I build things, break them on purpose, and write down what happened.

<details>
<summary><b>Open the box</b></summary>
<br>
<picture>
  <source media="(max-width: 600px)" srcset="art/cat-phone.svg">
  <img src="art/cat.svg" width="100%" alt="The cat, alive if the tests on Dot, toolscore and relay passed at the last look, and not doing well if one failed.">
</picture>

This one is real. [A small job](.github/workflows/cat.yml) checks the tests of the three projects below every six hours. If one fails, so does the cat.

</details>

## What’s in the boxes

<p>
<a href="https://github.com/Aryan-MP/dot-context-engine">
<picture>
  <source media="(max-width: 600px)" srcset="art/dot-phone.svg">
  <img src="art/dot.svg" width="100%" alt="Dot: plan in one AI tool, build in another.">
</picture>
</a>
</p>

[**Dot**](https://github.com/Aryan-MP/dot-context-engine) is a small service on your own machine. One AI coding tool leaves a plan in it, and the next one picks the same plan up.

<p>
<a href="https://github.com/Aryan-MP/toolscore">
<picture>
  <source media="(max-width: 600px)" srcset="art/toolscore-phone.svg">
  <img src="art/toolscore.svg" width="100%" alt="toolscore: does the model pick the right tool? Opus 5.6 picked 28 of 28, Haiku 5.5 picked 24 of 28.">
</picture>
</a>
</p>

[**toolscore**](https://github.com/Aryan-MP/toolscore) grades an MCP server by letting a real model use it. The dots are two real runs on a server I described badly on purpose: the big model coped, the small one didn’t.

<p>
<a href="https://github.com/Aryan-MP/relay">
<picture>
  <source media="(max-width: 600px)" srcset="art/relay-phone.svg">
  <img src="art/relay.svg" width="100%" alt="relay: a coding agent, from scratch, that stays in its box. Reading link/hosts answers: path escapes project root.">
</picture>
</a>
</p>

[**relay**](https://github.com/Aryan-MP/relay) is how I learned what’s inside a coding agent. Its first version could read files outside its folder without asking. [Here is everything that broke](https://github.com/Aryan-MP/relay#how-it-fails).

## Still in superposition

Cloud and system design. I’m reading *Designing Data-Intensive Applications* and building small versions of the real things, to find out where they give way.

I work in Python and TypeScript, mostly with MCP, SQLite, FastAPI, React and GitHub Actions.

Found a way to break something here? [Tell me how](mailto:aryanmp2003@gmail.com). No cats were harmed.
