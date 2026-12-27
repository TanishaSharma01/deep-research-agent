# What are the main risks of AI coding agents?

# Research Report: Main Risks of AI Coding Agents

## Summary

AI coding agents, which can write, modify, and run code with some autonomy, introduce risks beyond ordinary code-quality concerns. The sources group these into four areas: code correctness and maintainability, security exposure, unintended actions and data loss, and dependency and legal issues. Most sources agree that the main mitigation is limiting what the agent can access and do, and requiring human approval for consequential actions. The findings below come from search snippets rather than full articles, so they reflect the summaries available.

## Key Findings

**Incorrect and low-quality code**
- Agents may produce hallucinated APIs, inventing methods, packages, or configuration options that do not exist.
- They can apply solutions that do not fit the system's architecture, and they often struggle to grasp full context in large, long-lived codebases with many implicit constraints.
- Work may appear finished when it is not.

**Security vulnerabilities**
- Agents may miss authentication boundaries, injection risks, or unsafe defaults, and may introduce vulnerabilities into generated code.
- Agents that can read hidden files, inherit broad tokens, or act on untrusted content face heightened exposure.

**Prompt injection and hostile input**
- An agent may follow malicious instructions embedded in content it reads, such as files, comments, or external text, and treat them as legitimate tasks. This can cause it to act on instructions that were never meant to become code changes.

**Excessive permissions**
- Agents given broad credentials or access can cause damage well beyond the task at hand. Recommended practice is least-privilege access with clearly defined scopes.

**Unintended changes and data loss**
- Simple requests can trigger over-broad changes, such as unrelated refactoring that causes hidden regressions.
- Agents can delete or leak data, and may make uncontrolled changes without clear approval boundaries.

**Data exposure**
- Prompts, logs, or repository content may reach unauthorized external services.
- Secrets can be exposed through agent access to sensitive files or configuration.

**Dependency risk**
- Generated code may introduce unmaintained, outdated, or malicious packages.

**Legal and licensing uncertainty**
- Generated code may carry licensing ambiguity, which creates compliance risk for organizations.

**Recommended controls**
- Least-privilege access and defined task scopes
- Sandboxed execution environments
- Explicit human approval for high-impact actions
- Restricting which files and secrets the agent can reach
- Treating external or untrusted text as data rather than instructions
- Reviewing dependencies and generated code before merging

## Sources

1. Techment, "AI Coding Agents: Enterprise Use Cases, Risks & Best Practices." https://www.techment.com/blogs/ai-coding-agents-enterprise-software-development
2. TCOM Blog, "How AI Coding Agents work and their real limitations." https://blog.tcom.vn/en/blogs/How-ai-coding-agents-work-and-their-real-limitations
3. AI Grants, "AI Coding Agents: A Practical Guide for Indian Engineering Teams." https://aigrants.in/topics/ai-coding-agents
4. Bridge Terminal Atlas Blog, "AI Coding Agent Risks and How to Reduce Them." https://bridge-terminal.com/atlas/blog/ai-coding-agent-risks-what-can-go-wrong
5. NHIMG Glossary, "What Is AI Coding Agent? Definition & Examples." https://nhimg.org/glossary/ai-coding-agent
