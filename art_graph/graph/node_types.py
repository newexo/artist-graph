"""Node types for a professional graph."""


class ProfessionalNode:
    """A node in a professional graph: a person or a work, identified by id.

    A person and a work with the same id are different nodes.
    """

    id: int | str
    is_person: bool

    def __init__(self, id: int | str, is_person: bool):
        self.id = id
        self.is_person = is_person

    def __hash__(self):
        return hash(self.id) + hash(self.is_person)

    def __eq__(self, other):
        return self.id == other.id and self.is_person == other.is_person

    @property
    def description_str(self):
        """``"person"`` or ``"work"``."""
        return "person" if self.is_person else "work"

    def __str__(self):
        return "<{} {}>".format(self.description_str, self.id)

    def __repr__(self):
        return "ProfessionalNode({}, {})".format(repr(self.id), bool(self.is_person))


class PersonNode(ProfessionalNode):
    """A person in a professional graph."""

    def __init__(self, id):
        ProfessionalNode.__init__(self, id, True)

    def __repr__(self):
        return "PersonNode({})".format(repr(self.id))


class WorkNode(ProfessionalNode):
    """A work, such as a movie, in a professional graph."""

    def __init__(self, id):
        ProfessionalNode.__init__(self, id, False)

    def __repr__(self):
        return "WorkNode({})".format(repr(self.id))
