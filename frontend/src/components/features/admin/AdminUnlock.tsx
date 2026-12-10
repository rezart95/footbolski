import { useState, type FormEvent } from "react";
import { KeyRound } from "lucide-react";
import { Button } from "../../ui/Button";
import { Field, Input } from "../../ui/Field";
import { Notice } from "../../ui/Notice";

interface AdminUnlockProps {
  onUnlock: (key: string) => void;
  /** Shown when the key on this device was just refused. */
  rejected?: boolean;
}

/** Asks for the squad admins' key once per device. Phone numbers, scouting
 * notes and card edits stay locked until it is entered; the server checks it
 * on every request. */
export function AdminUnlock({ onUnlock, rejected = false }: AdminUnlockProps) {
  const [key, setKey] = useState("");

  function submit(event: FormEvent) {
    event.preventDefault();
    if (key.trim()) onUnlock(key);
  }

  return (
    <form className="grid gap-4" onSubmit={submit}>
      <p className="text-[17px] leading-relaxed text-fg/80">
        Phone numbers and scouting notes are locked on this phone. Enter the admin key to open them. You only need to do
        this once.
      </p>
      {rejected ? <Notice tone="error">That key didn&rsquo;t work. Check it and try again.</Notice> : null}
      <Field label="Admin key">
        <Input
          autoComplete="current-password"
          type="password"
          value={key}
          onChange={(e) => setKey(e.target.value)}
        />
      </Field>
      <div>
        <Button disabled={!key.trim()} icon={<KeyRound size={16} />} type="submit">
          Unlock
        </Button>
      </div>
    </form>
  );
}
