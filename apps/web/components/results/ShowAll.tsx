import { Icon } from "../icons";
import { Button } from "../ui";

export function ShowAll({ isOpen, onToggle, all, fewer }: { isOpen: boolean; onToggle: () => void; all: string; fewer: string }) {
  return (
    <Button look="quiet" size="sm" className="mt-2 -ml-3" aria-expanded={isOpen} onClick={onToggle}>
      {isOpen ? fewer : all}
      <Icon name="down" className={`size-5 transition-transform ${isOpen ? "rotate-180" : ""}`} />
    </Button>
  );
}
