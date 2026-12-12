// The six stages of the journey, in order, with their names and the
// picture beside each name. The ids match the server's.

export const STAGES = [
  { id: "gate", name: "Gate", story: "The Gate" },
  { id: "wand_shop", name: "Wand Shop", story: "Choose your wand" },
  { id: "attunement", name: "Attunement", story: "Attune your wand" },
  { id: "training_ground", name: "Bonding", story: "Bond with your wand" },
  { id: "practice_hall", name: "Practice Hall", story: "Practice" },
  { id: "spell_chamber", name: "Spell Chamber", story: "Cast spells" },
];

export function stageIndex(id) {
  return STAGES.findIndex((stage) => stage.id === id);
}
