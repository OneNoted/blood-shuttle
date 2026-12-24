const SLANT = 8

export function weave({nodes, visible, count, place, measure, room}) {
    const shown = nodes.map(node => node.rule === 0 || visible[node.rule])
    const owners = nodes.map(node => {
        let parent = node.parent
        while (parent !== null && !shown[parent]) parent = nodes[parent].parent
        return parent
    })
    const levels = nodes.map(() => 0)
    for (const [id, node] of nodes.entries()) {
        if (node.rule && shown[id]) levels[id] += 1
        if (node.parent !== null) levels[node.parent] = Math.max(levels[node.parent], levels[id])
    }
    const depth = Math.max(1, ...levels)
    const pitch = Math.min(58, Math.max(34, room / (depth + 1)))
    const height = Math.round(Math.min(32, pitch * .64))
    const floor = Math.round(depth * pitch + height / 2 + 24)
    const pieces = nodes.flatMap((node, id) => {
        if (!shown[id]) return []
        const gap = node.start === node.end ? 14 : 0
        const left = place(node.start) - gap, right = place(node.end) - gap
        const top = levels[id] ? Math.round(levels[id] * pitch - height / 2) : 0
        return [{
            id, rule: node.rule, start: node.start, end: node.end, label: node.label || node.symbol, level: levels[id],
            left, right, middle: (left + right) / 2, top, foot: levels[id] ? top + height : 0
        }]
    })
    widen(pieces, measure)
    const tops = new Map(pieces.map(piece => [piece.id, piece.top]))
    const drawn = pieces.filter(piece => piece.id < count)
    const threads = drawn.map(piece => {
        const loose = owners[piece.id] === null || owners[piece.id] >= count
        return {id: piece.id, level: piece.level, x: piece.middle, from: piece.foot, to: loose ? floor : tops.get(owners[piece.id]), loose}
    })
    return {ribbons: drawn.filter(piece => piece.level), threads, height, floor}
}

function widen(pieces, measure) {
    const rows = []
    for (const piece of pieces) if (piece.level) (rows[piece.level] ??= []).push(piece)
    for (const row of rows.filter(Boolean)) {
        row.sort((a, b) => a.middle - b.middle)
        const wanted = row.map(piece => measure(piece.label) / 2 + SLANT + 2)
        for (const [i, piece] of row.entries()) {
            const own = (piece.right - piece.left) / 2 - 2
            const next = row[i + 1], gap = next ? next.middle - piece.middle : Infinity
            const before = i ? piece.middle - row[i - 1].right - 4 : Infinity
            const after = next ? Math.max(gap / 2 - 2, gap - 4 - Math.max(wanted[i + 1], (next.right - next.left) / 2)) : Infinity
            const half = Math.max(own, Math.min(wanted[i], before, after), SLANT)
            piece.fits = half >= wanted[i] - 4
            piece.squeezes = !piece.fits && half >= measure(piece.label) * 10 / 14 / 2 + SLANT / 2 - 1
            piece.left = piece.middle - half
            piece.right = piece.middle + half
        }
    }
}
