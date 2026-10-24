import ConsentFlow from "../../components/oauth-consent";

export default async function ConsentPage({ searchParams }: {
  searchParams: Promise<{ authorization_id?: string }>;
}) {
  const params = await searchParams;
  return <ConsentFlow authorizationId={params.authorization_id || ""} />;
}
