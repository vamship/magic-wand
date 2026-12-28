// Writes the four scene backgrounds into assets/ (for a quick look).
const sharp = require("sharp");
const n = require("./nightfall");
(async () => {
  for (const [name, svg] of [["title", n.sceneTitle()], ["content0", n.sceneContent(0)],
    ["content1", n.sceneContent(1)], ["finale", n.sceneFinale()]]) {
    await sharp(Buffer.from(svg)).resize({ width: 1920 }).jpeg({ quality: 90 })
      .toFile("assets/bg-" + name + ".jpg");
  }
})();
