"""Well-known kinds and jobs for cinema.

Kind and job are open vocabularies: repositories in the cinema domain use these
values so that they agree, and add any others their source needs.
"""

from typing import Final

FILM: Final = "film"
SHORT: Final = "short"
TV_SERIES: Final = "tv series"
TV_EPISODE: Final = "tv episode"

ACTING: Final = "acting"
DIRECTING: Final = "directing"
WRITING: Final = "writing"
PRODUCING: Final = "producing"
