import {describe,it,expect} from "vitest";
import {apiUrl} from "../lib/api/client";
describe("API URL",()=>{it("normalizes slashes",()=>expect(apiUrl("http://localhost:8000/","/health")).toBe("http://localhost:8000/health"));});
