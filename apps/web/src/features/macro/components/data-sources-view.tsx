"use client";

import { useQuery } from "@tanstack/react-query";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import {
  Empty,
  EmptyDescription,
  EmptyHeader,
  EmptyTitle,
} from "@/components/ui/empty";
import { Skeleton } from "@/components/ui/skeleton";
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";
import { creditQueries } from "../api/queries";
import { macroAvailable } from "../api/service";

export function DataSourcesView() {
  const { data, isLoading, isError } = useQuery({
    ...creditQueries.list(),
    enabled: macroAvailable,
  });

  if (!macroAvailable || isError) {
    return (
      <Empty>
        <EmptyHeader>
          <EmptyTitle>Data sources are unavailable</EmptyTitle>
          <EmptyDescription>The QuFin API did not answer.</EmptyDescription>
        </EmptyHeader>
      </Empty>
    );
  }
  if (isLoading || !data) return <Skeleton className="h-64 w-full" />;

  return (
    <Card>
      <CardHeader>
        <CardTitle>Publishers</CardTitle>
        <CardDescription>{data.derivedNote}</CardDescription>
      </CardHeader>
      <CardContent>
        <Table>
          <TableHeader>
            <TableRow>
              <TableHead>Publisher</TableHead>
              <TableHead>Credit</TableHead>
              <TableHead>Data</TableHead>
              <TableHead>Licence</TableHead>
              <TableHead>If QuFin is sold</TableHead>
              <TableHead className="text-right">Series</TableHead>
            </TableRow>
          </TableHeader>
          <TableBody>
            {data.publishers.map((p) => (
              <TableRow key={p.publisher}>
                <TableCell className="font-medium">{p.publisher}</TableCell>
                <TableCell className="min-w-48 whitespace-normal break-words">
                  {p.credit}
                </TableCell>
                <TableCell>
                  {p.creditUrl ? (
                    <a
                      href={p.creditUrl}
                      target="_blank"
                      rel="noreferrer"
                      className="underline"
                    >
                      {p.creditUrl.replace("https://", "")}
                    </a>
                  ) : (
                    "—"
                  )}
                </TableCell>
                <TableCell>
                  {p.licenceSeries > 0 ? (
                    <span className="rounded border border-red-500 px-1 text-xs font-medium text-red-500">
                      License
                      {p.licenceSeries < p.series
                        ? ` (${p.licenceSeries} of ${p.series})`
                        : ""}
                    </span>
                  ) : (
                    "—"
                  )}
                </TableCell>
                <TableCell className="min-w-64 whitespace-normal">
                  {p.commercialCondition ?? "—"}
                </TableCell>
                <TableCell className="text-right tabular-nums">
                  {p.series}
                </TableCell>
              </TableRow>
            ))}
          </TableBody>
        </Table>
      </CardContent>
    </Card>
  );
}
