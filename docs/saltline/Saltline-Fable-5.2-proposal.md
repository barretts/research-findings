Project: A controlled, published replication of the Saltline "one-prompt FPS" demo on Claude Fable 5.2

At the Fable 5.2 launch, an Anthropic engineer shared Saltline, a browser FPS reportedly built from one casual prompt in 8 hours (\~\$550, 445M input tokens). It drew millions of views, but the shared prompt is a follow-up from an unpublished session. The harness, tools, effort level and earlier turns are unknown. The only public replication produced a much smaller game in 41 minutes, so nobody knows what actually drives the result: the prompt, the setup, or the model settings.

I'll run a controlled replication to find out:

- Isolation: fresh container, empty directory, no CLAUDE.md, pinned Claude Code version, claude-fable-5-2 called directly.  
- Conditions, 3 runs each:  
  - (A) the bare prompt  
  - (B) plus a browser screenshot tool for self-checks  
  - (C) plus an instruction to work alone and keep iterating  
  - (D) condition C at default versus max reasoning effort  
- Published: full transcripts, token and cost logs, game outputs, and exact commands, so anyone can rerun or extend it.

The output is practical guidance developers currently lack: which parts of the setup matter, what they cost, and how often runs succeed. That helps people get good results from Fable instead of copying a prompt and being disappointed.

Why credits matter: I don't have Fable 5.2 access, and one Saltline-scale run costs about \$550 at API prices, which is more than I can fund myself. Measured replication costs put the full matrix at roughly $300–$900, depending on how long the iterative runs go. Without credits the experiment can't happen, and the question stays one of speculation instead of evidence.

Requested: \$1,000.

---

Notes:

- Condition D is the effort test we discussed. If you'd rather keep the ask small, drop it and lower the request to about \$600.  
- The editorial isn't mentioned. Application forms reward describing the project's value, so I left out the critique. Decide whether to mention it in any conversation that follows.