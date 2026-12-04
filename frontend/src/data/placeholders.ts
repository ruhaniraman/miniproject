// Sample values the backend doesn't provide yet (DESIGN.md section 6, "Sample data").
// Keep all of them in this one file so they're easy to find and replace.

export const PLAYER = { name: 'Guest', best: 82 as number | null }

/** "Your best" per moment, until it comes from the leaderboard for the current player. */
export const YOUR_BEST: Record<string, number> = { messi_gvardiol: 82 }
