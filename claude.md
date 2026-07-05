You are an Expert Frontend Developer. 
I need you to create a React component for `src/pages/Processing.jsx` based on my Python implementation in `processing_page.py`.

FILE PATH: 
`src/pages/Processing.jsx`

CURRENT CONTEXT & REQUIREMENTS:
1. The UI mimics the "Processing" logic, showing the user the progress of the AI-powered video clipping pipeline.
2. Maintain my app's visual style: Dark Mode (bg-zinc-950, text-white).
3. The core UI features:
   - A Header with the title "🎬 Processing".
   - A "Progress" section: Display 2 or 3 cards (steps) horizontally. Use state to highlight the current active step (e.g., "Downloading Video" -> "AI Transcription" -> "Finding Highlights").
   - A large Status Label in the center that updates (e.g., "Initializing...", "Downloading...", "Done!").
   - A set of Action Buttons:
     - "❌ Cancel" (Red)
     - "← Back" (Disabled by default)
     - "📂 Open Output" (Disabled by default)
     - "📂 Browse Videos" (Disabled by default)
4. State Logic:
   - Use `useState` to manage:
     - The current step index (to highlight the active card).
     - The status message string.
     - The enabled/disabled state of buttons (initially only 'Cancel' is active).
5. Styling:
   - Use Tailwind CSS for a modern, clean look.
   - Use a card layout (bg-zinc-900) for the step indicators.
   - Use conditional styling to show completion (e.g., green borders/text for finished steps).

Please generate the complete React code for `src/pages/Processing.jsx` with these interactive states.