import { KeyRound, Trash2 } from "lucide-react";
import { useState } from "react";
import { call } from "../api";
import { useAction } from "../data";
import { forget, remember, type SavedKey } from "../keys";
import { Alarm, Button, CopyButton, Dialog } from "../ui/basics";

/** The key itself: copy it, replace it, take it out of this browser, or delete everything. */
export function KeyMenu({ saved }: { saved: SavedKey }) {
  const [open, setOpen] = useState(false);
  const [sure, setSure] = useState<"rotate" | "delete">();
  const { busy, error, run } = useAction();
  const close = () => {
    setOpen(false);
    setSure(undefined);
  };
  return (
    <>
      <Button onClick={() => setOpen(true)}>
        <KeyRound className="size-4" aria-hidden />
        Key
      </Button>
      {open && (
        <Dialog title={saved.name} close={close}>
          <div className="space-y-6 text-sm">
            <Row about="Anyone with this key can use the project. It is saved in this browser only.">
              <CopyButton text={saved.secret} label="Copy key" />
            </Row>
            <Row about="Get a new key for the same project. Apps that use the old one stop working at once.">
              {sure === "rotate" ? (
                <Button
                  kind="main"
                  busy={busy}
                  onClick={() =>
                    run(async () => {
                      const { key } = await call<{ key: string }>(saved.secret, "/key/rotate", { method: "POST" });
                      remember({ ...saved, secret: key });
                    })
                  }
                >
                  Yes, stop the old key
                </Button>
              ) : (
                <Button onClick={() => setSure("rotate")}>Rotate</Button>
              )}
            </Row>
            <Row about="Take the key out of this browser. The project stays on the server.">
              <Button onClick={() => forget(saved.id)}>Remove</Button>
            </Row>
            <Row about="Delete the project for good, with its documents, tests and history.">
              {sure === "delete" ? (
                <Button
                  kind="main"
                  busy={busy}
                  onClick={() =>
                    run(async () => {
                      await call(saved.secret, "/key", { method: "DELETE" });
                      forget(saved.id);
                    })
                  }
                >
                  Yes, delete it all
                </Button>
              ) : (
                <Button onClick={() => setSure("delete")}>
                  <Trash2 className="size-4" aria-hidden />
                  Delete
                </Button>
              )}
            </Row>
            <Alarm>{error}</Alarm>
          </div>
        </Dialog>
      )}
    </>
  );
}

function Row({ about, children }: { about: string; children: React.ReactNode }) {
  return (
    <div className="flex items-center justify-between gap-6">
      <p className="text-soft">{about}</p>
      {children}
    </div>
  );
}
