/* Native same-floor expanded/combined map sections. */
static const unsigned section_replacements[][2] = {
    {34,3}, /* section 34 = undrawn combined texture of 3 (Northern Corridor) and 4 (Tea Room): never named over them */
    {34,4},
    {9,19},
    {9,35},
    {15,30},
    {17,29},
    {17,36},
    {19,35},
    {23,33},
    {29,36},
    {52,54},
    {74,86},
    {77,102},
    {83,88},
    {92,103},
    {97,101},
    {110,128},
    {117,127},
};

/* Spawns keep their source room ID when the map switches to a replacement section. */
static int section_visited(const unsigned *visited, unsigned room) {
    if (room >= 256) return 0;
    if ((visited[room >> 5] >> (room & 31)) & 1) return 1;
    for (unsigned i = 0; i < sizeof section_replacements / sizeof *section_replacements; i++) {
        const unsigned *pair = section_replacements[i];
        unsigned section = pair[1];
        if (pair[0] == room && ((visited[section >> 5] >> (section & 31)) & 1)) return 1;
    }
    return 0;
}
