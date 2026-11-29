import { createContext, useCallback, useContext, useRef, useState, type ReactNode } from "react";
import { Modal } from "./Modal";
import { Button } from "./ui";

/** Ask the user a yes/no question; resolves true on yes. The question always comes from the server. */
type Ask = (question: string) => Promise<boolean>;

const ConfirmContext = createContext<Ask>(async () => false);
export const useConfirm = () => useContext(ConfirmContext);

export function ConfirmProvider({ children }: { children: ReactNode }) {
  const [question, setQuestion] = useState<string | null>(null);
  const settle = useRef<(yes: boolean) => void>(() => {});

  const ask = useCallback<Ask>(
    (text) =>
      new Promise<boolean>((resolve) => {
        settle.current(false); // A newer question replaces an unanswered one.
        settle.current = resolve;
        setQuestion(text);
      }),
    [],
  );

  const answer = (yes: boolean) => {
    settle.current(yes);
    settle.current = () => {};
    setQuestion(null);
  };

  return (
    <ConfirmContext.Provider value={ask}>
      {children}
      {question !== null && (
        <Modal
          title="Please confirm"
          onClose={() => answer(false)}
          footer={
            <>
              <span className="flex-1" />
              <Button variant="ghost" onClick={() => answer(false)}>No</Button>
              <Button variant="primary" autoFocus onClick={() => answer(true)}>Yes</Button>
            </>
          }
        >
          <p className="text-[15px] text-zinc-700 dark:text-zinc-300">{question}</p>
        </Modal>
      )}
    </ConfirmContext.Provider>
  );
}
