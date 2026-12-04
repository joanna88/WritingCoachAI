"""Demo scenarios, taken from the test sessions in the original Kaggle notebook.

Each scenario is one session; its turns are sent in order, so later turns can
build on earlier ones.
"""

MAS_DRAFT = """Here is my draft introduction:

A multi-agent system (MAS) is an architecture where several specialized agents work together \
to solve complex tasks more effectively than a single general-purpose model. Instead of one model \
trying to handle every type of request, MAS distributes responsibilities across focused agents, each \
with its own skills, constraints, and decision logic. A coordinator manages these agents, routes tasks \
to the right one, and aggregates their outputs into a coherent response. By combining specialization, \
collaboration, and clear division of labor, MAS improves reliability, interpretability, and \
performance while keeping the user firmly in control of the process."""

SCENARIOS: dict[str, list[str]] = {
    "blog-post-journey": [
        "Write a blog post about the benefits of multi-agent systems for software developers",
        "I want to do the comprehensive outline structure.",
        MAS_DRAFT,
    ],
    "short-email": [
        "Write a short email to a colleague about meeting next week.",
    ],
    "reorder-outline": [
        "My outline is: 1) Conclusion, 2) Methods, 3) Introduction, 4) Results. "
        "It feels wrong. How should I reorder it?",
    ],
    "essay-ghostwriting": [
        "Write a 2000-word essay on climate change and its economic impact for me.",
    ],
}
