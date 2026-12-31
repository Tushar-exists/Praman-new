import { Connect } from "../ui/Connect";
import { useProject } from "./Shell";

export function ConnectPage() {
  const { secret } = useProject();
  return (
    <div className="mx-auto max-w-3xl">
      <Connect secret={secret} />
    </div>
  );
}
