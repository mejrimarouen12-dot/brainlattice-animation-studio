"""Editorial package for BrainLattice's first YouTube episode.

This is deterministic pre-production metadata: it does not claim to predict virality
or replace real YouTube Analytics data.
"""

def volcano_youtube_package():
    return {
        "episode": "001",
        "topic": "Why Do Volcanoes Erupt?",
        "audience": "Curious learners and families",
        "language": "English",
        "format": "Vertical short-form episode; 70 seconds",
        "hook": "A mountain can look peaceful… while pressure is building underneath.",
        "promise": "In one minute, discover how rising magma and expanding gas can trigger an eruption.",
        "retention_beats": [
            {"time": "00:00-00:05", "purpose": "Open loop", "visual": "Quiet volcano; a subtle tremor and a glowing crack appear.", "line": "This mountain is hiding something powerful."},
            {"time": "00:05-00:14", "purpose": "Fast answer", "visual": "Camera dives below the crust toward glowing molten rock.", "line": "Deep underground, melted rock is called magma."},
            {"time": "00:14-00:24", "purpose": "Curiosity step", "visual": "Magma threads rise through cracks; Pip follows from a safe ledge.", "line": "It can rise through cracks and collect in a magma chamber."},
            {"time": "00:24-00:37", "purpose": "Surprise / analogy", "visual": "Gas bubbles swell in magma, like bubbles in fizzy soda.", "line": "As pressure drops, dissolved gases form bigger bubbles."},
            {"time": "00:37-00:50", "purpose": "Payoff build", "visual": "Rock trembles; pressure forces magma upward.", "line": "Those bubbles help push magma toward the surface."},
            {"time": "00:50-01:01", "purpose": "Main reveal", "visual": "Distant eruption in a wide cinematic shot; Pip stays behind a safe ridge.", "line": "When magma reaches the surface, it is called lava."},
            {"time": "01:01-01:10", "purpose": "Resolution + next-episode bridge", "visual": "Lava cools into rock; Pip discovers a new glowing clue in the rock.", "line": "But why do some volcanoes explode while others ooze? Let's investigate next."}
        ],
        "titles": [
            "Why Do Volcanoes Erupt? The Hidden Pressure Explained",
            "What Happens Beneath a Volcano Before It Erupts?",
            "Magma, Gas & Pressure: The Secret Behind Eruptions"
        ],
        "description": (
            "Why do volcanoes erupt? Join Pip as we travel beneath Earth's surface to discover "
            "how magma rises, gas bubbles expand, and pressure can trigger an eruption. "
            "A quick, cinematic science adventure from BrainLattice.\n\n"
            "Stay curious. Follow BrainLattice for the next discovery."
        ),
        "chapters": [
            {"time": "00:00", "title": "The mountain's hidden secret"},
            {"time": "00:05", "title": "What is magma?"},
            {"time": "00:14", "title": "Magma begins to rise"},
            {"time": "00:24", "title": "Gas bubbles build pressure"},
            {"time": "00:37", "title": "Pressure pushes upward"},
            {"time": "00:50", "title": "Magma becomes lava"},
            {"time": "01:01", "title": "What happens next?"}
        ],
        "thumbnail_brief": (
            "Vertical 9:16 close-up of Pip's expressive face in the foreground, a dramatic "
            "volcano glowing behind him, clear visual contrast, one focal point, no tiny details. "
            "If text is added in editing: 'WHY ERUPT?' in 2-3 large words."
        ),
        "pinned_comment": "What would you like Pip to investigate next: earthquakes, tsunamis, or black holes?",
        "hashtags": ["#Volcanoes", "#EarthScience", "#ScienceForEveryone", "#BrainLattice"],
        "editorial_checks": [
            "The first 2 seconds must show a visual change and pose a clear question.",
            "Every 8-12 seconds, introduce a new visual, reveal, or question.",
            "Keep Pip's design, backpack, goggles, and screen direction consistent.",
            "Show eruptions from a safe distance; do not imply viewers should approach lava.",
            "Use captions that are readable on a phone and do not cover Pip's face.",
            "End with a specific unanswered question that leads naturally into Episode 002."
        ],
        "honesty_note": (
            "These are editorial recommendations, not measured performance predictions. "
            "Use channel retention analytics after publication to revise future episodes."
        )
    }
