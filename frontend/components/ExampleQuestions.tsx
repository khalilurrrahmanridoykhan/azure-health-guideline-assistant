export const EXAMPLE_QUESTIONS = [
  "What is the dose of artemether-lumefantrine for a child weighing 10 kg?",
  "Is tafenoquine recommended for pregnant women?",
  "What testing is required before giving primaquine?",
  "What is mass drug administration (MDA) used for?",
];

export default function ExampleQuestions({
  onSelect,
  disabled,
}: {
  onSelect: (question: string) => void;
  disabled: boolean;
}) {
  return (
    <div className="flex flex-wrap gap-2">
      {EXAMPLE_QUESTIONS.map((question) => (
        <button
          key={question}
          type="button"
          disabled={disabled}
          onClick={() => onSelect(question)}
          className="rounded-full border border-zinc-300 px-3 py-1.5 text-sm text-zinc-700 hover:bg-zinc-100 disabled:opacity-50 dark:border-zinc-700 dark:text-zinc-300 dark:hover:bg-zinc-800"
        >
          {question}
        </button>
      ))}
    </div>
  );
}
