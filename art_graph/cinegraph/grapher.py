"""Build professional graphs: works linked to the people who made them."""

import networkx as nx

from .node_types import PersonNode, WorkNode

verbose = False


def blurt(s):
    """Print ``s`` if the module's ``verbose`` flag is set."""
    if verbose:
        print(s)


def add_arc(g: nx.Graph, work, person, job=None):
    """Connect a work and a person in a professional graph.

    Adds the work and the person as nodes if they are not already in the graph.
    Calling it again for the same pair with another job adds that job to the
    edge's set of jobs.

    Args:
        g: The graph to add to.
        work: Id of a work, such as a movie, document or music album.
        person: Id of a person who took part in making the work.
        job: The job the person did on the work, or None to record no job.
    """
    blurt("{} to {}".format(work, person))
    work = WorkNode(work)
    person = PersonNode(person)
    if work not in g.nodes:
        g.add_node(work)
    if person not in g.nodes:
        g.add_node(person)
    if (work, person) not in g.edges:
        g.add_edge(work, person, job=set())
    if job is not None:
        g.edges[(work, person)]["job"].add(job)


def try_get(id, getter):
    """Look up an id with ``getter``, or return None if it raises ValueError."""
    try:
        return getter(id)
    except ValueError as e:
        blurt(e)


def try_get_objects(ids: str, getter):
    """Look up each id in a comma-separated string, skipping ids not found."""
    rv = []
    for id in ids.split(","):
        obj = try_get(id, getter)
        if obj is not None:
            rv.append(obj)
    return rv


def interpret_objects(objs, getter):
    """Return objects given either as objects or as a comma-separated string of ids.

    Args:
        objs: A list of objects, returned unchanged, or a comma-separated string
            of ids.
        getter: Looks up an object by id. An id it raises ValueError for is
            skipped.

    Returns:
        A list of objects.
    """
    blurt("interpreting {}".format(objs))
    if type(objs) is str:
        return try_get_objects(objs, getter)
    return objs


class GraphMaker:
    """Builds a professional graph by traversing a database of works and people.

    Subclasses implement ``people_from_work`` and ``works_from_person`` for a
    particular database.
    """

    def __init__(self, ia, g: nx.Graph = None):
        """Start a graph, or add to an existing one.

        Args:
            ia: The database of works and people, such as an IMDbPY object.
            g: The graph to add to. If None, a new graph is created.
        """
        self.depth_record = dict()
        self.ia = ia
        if g is None:
            g = nx.Graph()
        self.g = g

    def people_from_work(self, work):
        """Look up the people who contributed to a work.

        Args:
            work: Id of a work in the database.

        Returns:
            A list of (person, job) pairs.
        """
        raise NotImplementedError()

    def works_from_person(self, person):
        """Look up the works a person contributed to.

        Args:
            person: Id of a person in the database.

        Returns:
            A list of works.
        """
        raise NotImplementedError()

    def traverse_from_person(self, person, depth):
        """Add a person's works to the graph, and traverse from each of them.

        Args:
            person: Id of a person in the database.
            depth: How many more works deep to go. Stops at zero or below.
        """
        if depth <= 0:
            blurt("done")
            return

        blurt("person {} depth {}".format(person, depth))

        for work in self.works_from_person(person):
            self.traverse_from_work(work, depth)

    def traverse_from_work(self, work, depth):
        """Add a work's collaborators to the graph, and traverse from each of them.

        A work already traversed at this depth or deeper is not traversed again.

        Args:
            work: Id of a work in the database.
            depth: How many more works deep to go, counting this one. Stops at
                zero or below.
        """
        if depth <= 0:
            blurt("done")
            return

        blurt("work {} depth {}".format(work, depth))

        if work not in self.depth_record:
            self.depth_record[work] = depth
        else:
            if depth > self.depth_record[work]:
                self.depth_record[work] = depth
            else:
                blurt("already explored")
                return

        people_jobs = self.people_from_work(work)

        for person, job in people_jobs:
            add_arc(self.g, work, person, job=job)

        for person, _ in people_jobs:
            self.traverse_from_person(person, depth - 1)

    def traverse(self, depth, works=None, people=None):
        """Populate the graph, starting from any number of works and people.

        Args:
            depth: How many works deep to go from each starting point.
            works: Ids of works to start from, or None.
            people: Ids of people to start from, or None.
        """
        if works is not None:
            for work in works:
                self.traverse_from_work(work, depth)
        if people is not None:
            for person in people:
                self.traverse_from_person(person, depth)
