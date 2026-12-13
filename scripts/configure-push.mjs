import {generateKeyPairSync} from "node:crypto";
import {readFileSync, writeFileSync} from "node:fs";

const [, , envFile, contact] = process.argv;
if (!envFile || !contact || !/^(https:\/\/[^\s#]+|mailto:[^\s#@]+@[^\s#@]+)$/.test(contact)) {
  throw new Error("Usage: node scripts/configure-push.mjs <env file> <HTTPS site URL or mailto address>");
}

const contents = readFileSync(envFile, "utf8");
const value = name => new RegExp(`^${name}=([^\\r\\n]+)`, "m").exec(contents)?.[1]?.trim();
let privateValue = value("VAPID_PRIVATE_KEY");
let publicValue = value("VAPID_PUBLIC_KEY");
if (Boolean(privateValue) !== Boolean(publicValue)) {
  throw new Error("Both VAPID keys must be present together. Restore the missing key before continuing.");
}
if (!privateValue) {
  const {publicKey, privateKey} = generateKeyPairSync("ec", {namedCurve: "prime256v1"});
  const publicPoint = publicKey.export({format: "jwk"});
  publicValue = Buffer.concat([Buffer.from([4]), Buffer.from(publicPoint.x, "base64url"),
    Buffer.from(publicPoint.y, "base64url")]).toString("base64url");
  privateValue = privateKey.export({type: "pkcs8", format: "der"}).toString("base64url");
}

const remainder = contents.replace(/^VAPID_(PRIVATE_KEY|PUBLIC_KEY|SUBJECT)=[^\r\n]*(?:\r?\n|$)/gm, "").trimEnd();
writeFileSync(envFile, `${remainder}\nVAPID_PUBLIC_KEY=${publicValue}\nVAPID_PRIVATE_KEY=${privateValue}\nVAPID_SUBJECT=${contact}\n`);
console.log("Browser push credentials saved.");
